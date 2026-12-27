// Logica senza interfaccia: divisione del testo, chiamate a Gemini, ritenti. Si prova anche con Node (prove/).
import { MODELLI, PROMPT } from "./config.js";

export const PAROLE_BLOCCO = 850;
const PAROLE_CONTESTO = 100;
const SILENZIO = "[SILENZIO]";
export const MSG_QUOTA = "La quota giornaliera gratuita di Google è finita. Torna domani dopo le 9: si riprende da qui.";
const SICUREZZA = ["HARASSMENT", "HATE_SPEECH", "SEXUALLY_EXPLICIT", "DANGEROUS_CONTENT"]
  .map((c) => ({ category: `HARM_CATEGORY_${c}`, threshold: "BLOCK_ONLY_HIGH" }));

export class ErroreGemini extends Error {
  constructor(messaggio, tipo) { super(messaggio); this.tipo = tipo; }     // chiave | quota | minuto | modello | altro
}

export function dividi(testo, parole = PAROLE_BLOCCO) {
  const p = testo.trim().split(/\s+/).filter(Boolean);
  if (!p.length) return [];
  const n = Math.max(1, Math.ceil(p.length / parole)), base = Math.floor(p.length / n), resto = p.length % n;
  const blocchi = [];
  for (let i = 0, k = 0; i < n; i++) {
    const quante = base + (i < resto ? 1 : 0);
    blocchi.push(p.slice(k, k + quante).join(" "));
    k += quante;
  }
  return blocchi;
}

// una sola passata: il testo inserito può contenere graffe o "$&" senza effetti
export const riempi = (modello, valori) => modello.replace(/\{(\w+)\}/g, (tutto, k) => (k in valori ? String(valori[k]) : tutto));

export function classifica(stato, testo) {
  const t = testo.toLowerCase().replace(/[_\s]/g, "");
  if (stato === 429) return t.includes("perday") ? "quota" : "minuto";
  if (t.includes("apikeyinvalid") || t.includes("apikeynotvalid") || stato === 401 || stato === 403) return "chiave";
  if (stato === 404) return "modello";
  return "altro";
}

const attendi = (ms, segnale) => new Promise((ok, no) => {
  const t = setTimeout(ok, ms);
  segnale?.addEventListener("abort", () => { clearTimeout(t); no(segnale.reason); }, { once: true });
});

export class Gemini {
  constructor({ chiavi, base = "https://generativelanguage.googleapis.com", segnale, avvisa = () => {}, dormi = attendi, prendi = (...a) => fetch(...a) }) {
    Object.assign(this, { chiavi, base, segnale, avvisa, dormi, prendi });
    this.finiti = new Map();          // "modello|numero della chiave" da non richiamare → "quota" | "modello"
    this.rifiutate = new Set();       // numeri delle chiavi che Google non accetta
    this.giro = 0;
  }

  async chiama(chiave, modello, parti, config, secondi = 300) {
    let r, corpo;
    const limite = AbortSignal.timeout(secondi * 1000);
    try {
      r = await this.prendi(`${this.base}/v1beta/models/${modello}:generateContent`, {
        method: "POST",
        headers: { "content-type": "application/json", ...(chiave ? { "x-goog-api-key": chiave } : {}) },
        body: JSON.stringify({ contents: [{ role: "user", parts: parti }], generationConfig: config, safetySettings: SICUREZZA }),
        signal: this.segnale ? AbortSignal.any([this.segnale, limite]) : limite,
      });
      corpo = await r.text();
    } catch (e) {
      this.segnale?.throwIfAborted();
      throw new ErroreGemini(limite.aborted ? `nessuna risposta in ${secondi} secondi` : "connessione non riuscita", "altro");
    }
    if (!r.ok) {
      let msg = corpo;
      try { msg = JSON.parse(corpo).error.message; } catch { /* resta il testo */ }
      throw new ErroreGemini(msg.slice(0, 300), classifica(r.status, corpo));
    }
    const c = JSON.parse(corpo).candidates?.[0];
    const testo = (c?.content?.parts ?? []).filter((p) => !p.thought).map((p) => p.text ?? "").join("");
    return { testo, fine: c?.finishReason };
  }

  // Combinazioni ancora utilizzabili: prima il modello principale con tutte le chiavi, poi la riserva. A ogni giro si parte
  // da una chiave diversa, così il lavoro si divide.
  vive(modelli) {
    const n = this.chiavi.length, da = this.giro++ % n;
    const giro = this.chiavi.map((_, i) => (da + i) % n).filter((k) => !this.rifiutate.has(k));
    if (!giro.length) throw new ErroreGemini(n > 1 ? "Google non accetta nessuna di queste chiavi: controlla di averle copiate tutte intere."
      : "Google non accetta questa chiave: controlla di averla copiata tutta.", "chiave");
    return modelli.flatMap((m) => giro.map((k) => [m, k])).filter(([m, k]) => !this.finiti.has(`${m}|${k}`));
  }

  // Quota finita, chiave rifiutata o modello ritirato → si passa alla combinazione dopo senza contare un tentativo.
  // `alterna`: i modelli si danno il cambio a ogni errore; altrimenti la riserva entra solo negli ultimi due tentativi.
  async conRitenti(modelli, tentativi, cosa, prova, alterna = false) {
    const quale = (k) => (this.chiavi.length > 1 ? ` (chiave ${k + 1})` : "");
    let ultimo = "";
    for (let n = 0; n < tentativi;) {
      const vive = this.vive(modelli);
      if (!vive.length) {
        if ([...this.finiti].some(([c, t]) => t === "quota" && modelli.includes(c.split("|")[0]))) throw new ErroreGemini(MSG_QUOTA, "quota");
        throw new ErroreGemini(`I modelli ${modelli.join(" e ")} non esistono più: vanno aggiornati in config.js.`, "modello");
      }
      const nomi = [...new Set(vive.map(([m]) => m))];
      const scelto = alterna ? nomi[n % nomi.length] : n >= tentativi - 2 ? nomi.at(-1) : nomi[0];
      const [m, k] = vive.find(([x]) => x === scelto);
      try {
        return await prova(m, this.chiavi[k]);
      } catch (e) {
        this.segnale?.throwIfAborted();
        if (e.tipo === "chiave") {
          if (this.chiavi.length > 1 && !this.rifiutate.has(k)) this.avvisa(`Google non accetta la chiave ${k + 1}: continuo con le altre.`);
          this.rifiutate.add(k);
          continue;
        }
        if (e.tipo === "quota") {
          if (!this.finiti.has(`${m}|${k}`)) this.avvisa(`${m}${quale(k)}: quota di oggi finita.`);
          this.finiti.set(`${m}|${k}`, "quota");
          continue;
        }
        if (e.tipo === "modello") {
          this.avvisa(`${m}: modello non più disponibile.`);
          this.chiavi.forEach((_, i) => this.finiti.set(`${m}|${i}`, "modello"));
          continue;
        }
        ultimo = e.message;
        if (++n >= tentativi) break;
        const s = e.tipo === "minuto" ? 10 + 20 * n : 8 * n;
        this.avvisa(`${cosa}${quale(k)}: ${ultimo.slice(0, 120)} Riprovo tra ${s} secondi.`);
        await this.dormi(s * 1000, this.segnale);
      }
    }
    throw new ErroreGemini(`${cosa} non riuscita: ${ultimo}`, "altro");
  }

  trascrivi(base64, mime, lingua, cosa) {
    return this.conRitenti(MODELLI.trascrizione, 6, cosa, async (m, chiave) => {
      const dedicato = m.includes("transcribe");      // fatti apposta: niente prompt né ragionamento
      const audio = { inlineData: { mimeType: mime, data: base64 } };
      const r = await this.chiama(chiave, m, dedicato ? [audio] : [audio, { text: PROMPT[lingua].transcriber }],
        { temperature: 0, maxOutputTokens: 65536, ...(dedicato ? {} : { thinkingConfig: { thinkingLevel: "LOW" } }) });
      if (r.fine === "MAX_TOKENS") throw new ErroreGemini("trascrizione troncata.", "altro");
      if (!r.testo.trim()) {
        if (dedicato && r.fine === "STOP") return "";                           // non parla nessuno (la pausa)
        throw new ErroreGemini("risposta vuota.", "altro");
      }
      return r.testo.replaceAll(SILENZIO, "").trim();
    }, true);
  }

  // Se la pulizia non riesce si va avanti col testo originale: non è un motivo per fermarsi.
  async pulisci(blocchi, i, lingua) {
    const prima = i ? blocchi[i - 1].split(" ").slice(-PAROLE_CONTESTO).join(" ") : "Inizio";
    const dopo = i < blocchi.length - 1 ? blocchi[i + 1].split(" ").slice(0, PAROLE_CONTESTO).join(" ") : "Fine";
    const testo = riempi(PROMPT[lingua].refiner, { previous_context: prima, current_chunk: blocchi[i], next_context: dopo });
    try {
      return await this.conRitenti([MODELLI.pulizia], 3, `Pulizia del blocco ${i + 1}`, async (m, chiave) => {
        const r = await this.chiama(chiave, m, [{ text: testo }], { temperature: 0.1, maxOutputTokens: 8192 }, 180);
        if (r.testo.split(/\s+/).length < 0.5 * blocchi[i].split(" ").length) throw new ErroreGemini("testo accorciato.", "altro");
        return r.testo;
      });
    } catch (e) {
      this.segnale?.throwIfAborted();
      if (e.tipo === "chiave") throw e;
      return blocchi[i];
    }
  }

  appunti(blocco, i, totale, lingua) {
    const testo = riempi(PROMPT[lingua].notes_generator, { chunk_text: blocco, part_number: i + 1, total_parts: totale })
      + "\n\nIMPORTANTE: Usa titoli, sottotitoli e vai a capo spesso.";
    return this.conRitenti(MODELLI.appunti, 5, `Appunti, blocco ${i + 1}`, async (m, chiave) => {
      const r = await this.chiama(chiave, m, [{ text: testo }],
        { temperature: 0.3, topP: 0.95, maxOutputTokens: 65536, thinkingConfig: { thinkingLevel: "HIGH" } }, 420);
      if (!r.testo.trim()) throw new ErroreGemini("risposta vuota.", "altro");
      if (r.fine === "MAX_TOKENS") throw new ErroreGemini("risposta troncata.", "altro");
      if (r.testo.length > 500 && r.testo.split("\n").length < 6) throw new ErroreGemini("testo senza a capo.", "altro");
      return r.testo.trim();
    });
  }
}

// `lavori` in parallelo con un tetto; risultati nell'ordine di partenza. Un errore non ferma gli altri: torna al suo posto.
export async function insieme(elementi, tetto, fn) {
  const esiti = new Array(elementi.length);
  let k = 0;
  await Promise.all(Array.from({ length: Math.min(tetto, elementi.length) }, async () => {
    while (k < elementi.length) {
      const i = k++;
      try { esiti[i] = { ok: await fn(elementi[i], i) }; } catch (e) { esiti[i] = { errore: e }; }
    }
  }));
  return esiti;
}
