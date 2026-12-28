// Prende un file audio o video dal disco e ne ricava pezzi di audio leggeri. Tutto nel browser: il file non viene mai
// caricato per intero in memoria e il video non esce dal computer.
import { ALL_FORMATS, BlobSource, BufferTarget, Conversion, Input, OggOutputFormat, Output, WavOutputFormat, canEncodeAudio }
  from "./lib/mediabunny.min.mjs?v=7adc70e2";

const MINUTI = 10;

export async function apri(file) {
  const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
  let traccia;
  try { traccia = await input.getPrimaryAudioTrack(); } catch {
    throw new Error("Non riesco a leggere questo file. Prova con mp4, m4a, mp3, wav o webm.");
  }
  if (!traccia) throw new Error("In questo file non c'è audio.");
  if (!(await traccia.canDecode())) throw new Error("Questo browser non sa leggere l'audio del file. Prova con Chrome o Edge aggiornati.");
  const opus = await canEncodeAudio("opus", { numberOfChannels: 1, sampleRate: 48000, bitrate: 32000 });
  // senza Opus si usa il WAV, che pesa molto di più: pezzi più corti per stare nel limite di una richiesta (20 MB)
  const passo = (opus ? MINUTI : MINUTI / 2) * 60;
  const inizio = Math.max(0, await traccia.getFirstTimestamp()), fine = await traccia.computeDuration();
  const pezzi = [];
  for (let da = inizio; da < fine; da += passo) pezzi.push([da, Math.min(da + passo, fine)]);
  if (pezzi.length > 1 && fine - pezzi.at(-1)[0] < 3) pezzi.pop();            // avanzo minimo: il modello inventerebbe

  // Il file si riapre per ogni pezzo e poi si chiude: tenendolo aperto, in Safari la memoria cresce fino alla fine.
  async function pezzo(i, progresso) {
    const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
    try { return await prepara(input, i, progresso); } finally { input.dispose(); }
  }
  async function prepara(input, i, progresso) {
    const target = new BufferTarget();
    const conv = await Conversion.init({
      input, tracks: "primary", showWarnings: false, copy: false,
      output: new Output({ format: opus ? new OggOutputFormat() : new WavOutputFormat(), target }),
      trim: { start: pezzi[i][0], end: pezzi[i][1] },
      video: { discard: true }, tags: {},
      audio: { numberOfChannels: 1, ...(opus ? { codec: "opus", sampleRate: 48000, bitrate: 32000 } : { codec: "pcm-s16", sampleRate: 16000 }) },
    });
    if (!conv.isValid) throw new Error("Questo browser non riesce a preparare l'audio. Prova con Chrome o Edge aggiornati.");
    conv.onProgress = progresso;
    await conv.execute();
    return { blob: new Blob([target.buffer]), mime: opus ? "audio/ogg" : "audio/wav" };
  }
  input.dispose();
  return { durata: fine - inizio, pezzi, pezzo };
}

export const inBase64 = (blob) => new Promise((ok, no) => {
  const r = new FileReader();
  r.onload = () => ok(r.result.slice(r.result.indexOf(",") + 1));
  r.onerror = () => no(r.error);
  r.readAsDataURL(blob);
});
