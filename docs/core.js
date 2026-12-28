// Logica senza interfaccia: divisione del testo, chiamate a Gemini, ritenti. Si prova anche con Node (prove/).
import { MODELLI, PROMPT } from "./config.js?v=7adc70e2";

export const PAROLE_BLOCCO = 850;
const PAROLE_CONTESTO = 100;
const SILENZIO = "[SILENZIO]";
export const MSG_QUOTA = "La quota giornaliera gratuita di Google è finita. Torna domani dopo le 9: si riprende da qui.";
const SICUREZZA = ["HARASSMENT", "HATE_SPEECH", "SEXUALLY_EXPLICIT", "DANGEROUS_CONTENT"]
  .map((c) => ({ category: `HARM_CATEGORY_${c}`, threshold: "BLOCK_ONLY_HIGH" }));

export class ErroreGemini extends Error {
  constructor(messaggio, tipo, corpo = "") { super(messaggio); Object.assign(this, { tipo, attesa: attesaChiesta(corpo), limite: qualeLimite(corpo) }); }     // chiave | quota | minuto | modello | altro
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

// Quanti secondi chiede di aspettare Google in un 429 ("retryDelay": "23s"); se non lo dice, 30.
export const attesaChiesta = (corpo) => Math.min(90, Math.max(5, Math.ceil(Number((corpo.match(/"retryDelay":\s*"([\d.]+)s"/) ?? corpo.match(/retry in ([\d.]+)s/))?.[1] ?? 30))));

// "GenerateContentInputTokensPerModelPerMinute…" → che cosa è finito, detto in italiano.
export function qualeLimite(corpo) {
  const breve = corpo.match(/limit: (\d+) ([\w ]+?) per /);
  const id = corpo.match(/"quotaId":\s*"([^"]+)"/)?.[1] ?? breve?.[2] ?? "", valore = corpo.match(/"quotaValue":\s*"(\d+)"/)?.[1] ?? breve?.[1];
  const cosa = /token/i.test(id) ? "quantità di audio e testo" : /request/i.test(id) ? "numero di richieste" : "";
  return cosa ? ` (${cosa}${valore ? `, massimo ${valore}` : ""})` : "";
}

// Risposta a flusso (righe "data: {…}") → testo e motivo della fine. Il ragionamento si scarta.
export function leggiFlusso(corpo) {
  let testo = "", fine;
  for (const riga of corpo.split(/\r?\n/)) {
    if (!riga.startsWith("data:")) continue;
    const d = JSON.parse(riga.slice(5));
    if (d.error) throw new ErroreGemini(String(d.error.message).slice(0, 300), classifica(d.error.code, JSON.stringify(d.error)), JSON.stringify(d.error));
    const c = d.candidates?.[0];
    testo += (c?.content?.parts ?? []).filter((p) => !p.thought).map((p) => p.text ?? "").join("");
    fine = c?.finishReason ?? d.promptFeedback?.blockReason ?? fine;
  }
  return { testo, fine };
}

const attendi = (ms, segnale) => new Promise((ok, no) => {
  const t = setTimeout(ok, ms);
  segnale?.addEventListener("abort", () => { clearTimeout(t); no(segnale.reason); }, { once: true });
});

export class Gemini {
  constructor({ chiavi, base = "https://generativelanguage.googleapis.com", segnale, avvisa = () => {}, dormi = attendi, ora = () => Date.now(), prendi = (...a) => fetch(...a) }) {
    Object.assign(this, { chiavi, base, segnale, avvisa, dormi, ora, prendi });
    this.finiti = new Map();          // "modello|numero della chiave" da non richiamare → "quota" | "modello"
    this.rifiutate = new Set();       // numeri delle chiavi che Google non accetta
    this.giro = 0;
    this.ritmi = new Map();           // "modello|chiave" → { partite, libera, passo, frenata }: vedi turno()
  }

  async richiesta(metodo, percorso, chiave, corpo, secondi) {
    let r, testo;
    const inizio = this.ora(), limite = AbortSignal.timeout(secondi * 1000);
    try {
      r = await this.prendi(`${this.base}/v1beta/${percorso}`, {
        method: metodo,
        headers: { "content-type": "application/json", ...(chiave ? { "x-goog-api-key": chiave } : {}) },
        ...(corpo ? { body: JSON.stringify(corpo) } : {}),
        signal: this.segnale ? AbortSignal.any([this.segnale, limite]) : limite,
      });
      testo = await r.text();
    } catch {
      this.segnale?.throwIfAborted();
      throw new ErroreGemini(limite.aborted ? `nessuna risposta in ${secondi} secondi.` : `connessione caduta dopo ${Math.round((this.ora() - inizio) / 1000)} secondi.`, "rete");
    }
    if (!r.ok) {
      let msg = testo;
      try { msg = JSON.parse(testo).error.message; } catch { /* resta il testo */ }
      throw new ErroreGemini(msg.slice(0, 300), classifica(r.status, testo), testo);
    }
    return testo;
  }

  // Per i lavori brevi: una richiesta sola, la risposta arriva a flusso.
  async chiama(chiave, modello, parti, config, secondi = 300) {
    const esito = leggiFlusso(await this.richiesta("POST", `models/${modello}:streamGenerateContent?alt=sse`, chiave,
      { contents: [{ role: "user", parts: parti }], generationConfig: config, safetySettings: SICUREZZA }, secondi));
    if (!esito.fine) throw new ErroreGemini("risposta interrotta a metà.", "altro");
    return esito;
  }

  // Per i lavori lunghi: Google lavora per conto suo e si passa a chiedere se ha finito. Nessuna connessione resta aperta in
  // silenzio (alcuni browser e reti la chiudono), e se un controllo cade il lavoro continua. Alla fine si cancella da Google.
  async inSottofondo(chiave, modello, testo, config, secondi = 900) {
    const { id } = JSON.parse(await this.richiesta("POST", "interactions", chiave,
      { model: modello, input: testo, background: true, store: true, generation_config: config }, 60));
    const scadenza = this.ora() + secondi * 1000;
    try {
      for (let cadute = 0; ;) {
        await this.dormi(5000, this.segnale, "controllo");
        if (this.ora() > scadenza) throw new ErroreGemini(`nessuna risposta in ${secondi / 60} minuti.`, "altro");
        let d;
        try {
          d = JSON.parse(await this.richiesta("GET", `interactions/${id}`, chiave, null, 30));
          cadute = 0;
        } catch (e) {
          this.segnale?.throwIfAborted();
          if (++cadute >= 12) throw new ErroreGemini(e.message, "altro");
          continue;
        }
        if (d.status === "in_progress") continue;
        if (d.status !== "completed") {
          const c = JSON.stringify(d.error ?? "");
          throw new ErroreGemini(d.error?.message ?? `risposta non completa (${d.status}).`, d.error ? classifica(d.error.code === "too_many_requests" ? 429 : 0, c) : "altro", c);
        }
        return (d.steps ?? d.outputs ?? []).filter((p) => p.type !== "user_input" && p.type !== "thought")
          .flatMap((p) => p.content ?? []).map((p) => p.text ?? "").join("");
      }
    } finally {
      this.prendi(`${this.base}/v1beta/interactions/${id}`, { method: "DELETE", keepalive: true, headers: chiave ? { "x-goog-api-key": chiave } : {} }).catch(() => {});
    }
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

  ritmo(id) { return this.ritmi.get(id) ?? this.ritmi.set(id, { partite: [], libera: 0, passo: 0, frenata: -1 }).get(id); }

  manca(coppia) { return Math.max(0, this.ritmo(coppia.join("|")).libera - this.ora()); }

  // Aspetta che il modello con quella chiave sia libero. Si parte senza freni; al primo «troppo in un minuto» si impara il passo.
  async turno(id) {
    const r = this.ritmo(id);
    for (let manca; (manca = r.libera - this.ora()) > 0;) await this.dormi(manca, this.segnale);
    const adesso = this.ora();
    if (r.passo) r.libera = adesso + r.passo;
    r.partite = [...r.partite.filter((t) => t > adesso - 60_000), adesso];
    return adesso;
  }

  // Limite al minuto (di richieste o di audio): le richieste accettate nell'ultimo minuto dicono quante ce ne stanno.
  // Si fermano tutte insieme per il tempo chiesto da Google, poi ripartono distanziate.
  rallenta(id, partita, secondi) {
    const r = this.ritmo(id), adesso = this.ora();
    r.partite = r.partite.filter((t) => t !== partita);
    const passo = Math.min(60_000, Math.ceil(60_000 / Math.max(1, r.partite.filter((t) => t > adesso - 60_000).length)));
    r.passo = Math.max(r.passo, passo);
    r.libera = Math.max(r.libera, adesso + secondi * 1000);
    const nuova = partita > r.frenata;            // le richieste già partite prima della frenata non sono una notizia
    if (nuova) r.frenata = adesso;
    return nuova;
  }

  // Quota finita, chiave rifiutata o modello ritirato → si passa alla combinazione dopo senza contare un tentativo.
  // `alterna`: i modelli si danno il cambio a ogni errore; altrimenti la riserva entra solo negli ultimi due tentativi.
  async conRitenti(modelli, tentativi, cosa, prova, alterna = false) {
    const quale = (k) => (this.chiavi.length > 1 ? ` (chiave ${k + 1})` : "");
    let ultimo = "";
    for (let n = 0, frenate = 0; n < tentativi;) {
      const vive = this.vive(modelli);
      if (!vive.length) {
        if ([...this.finiti].some(([c, t]) => t === "quota" && modelli.includes(c.split("|")[0]))) throw new ErroreGemini(MSG_QUOTA, "quota");
        throw new ErroreGemini(`I modelli ${modelli.join(" e ")} non esistono più: vanno aggiornati in config.js.`, "modello");
      }
      const nomi = [...new Set(vive.map(([m]) => m))];
      const scelto = alterna ? nomi[n % nomi.length] : n >= tentativi - 2 ? nomi.at(-1) : nomi[0];
      const [m, k] = vive.filter(([x]) => x === scelto)                          // la chiave che si libera prima
        .reduce((a, b) => (this.manca(b) < this.manca(a) ? b : a));
      const id = `${m}|${k}`, partita = await this.turno(id);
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
        if (e.tipo === "minuto" && ++frenate <= 15) {                            // non è un errore: si aspetta e basta
          if (this.rallenta(id, partita, e.attesa)) this.avvisa(`${m}${quale(k)}: raggiunto il limite al minuto di Google${e.limite}. Rallento e riprendo tra ${e.attesa} secondi.`);
          continue;
        }
        ultimo = e.message;
        if (++n >= tentativi) break;
        const s = 8 * n;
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
      const r = await this.chiama(chiave, m, dedicato ? [audio] : [audio, { text: PROMPT[lingua].trascrizione }],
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
    const prima = i ? blocchi[i - 1].split(" ").slice(-PAROLE_CONTESTO).join(" ") : PROMPT[lingua].inizio;
    const dopo = i < blocchi.length - 1 ? blocchi[i + 1].split(" ").slice(0, PAROLE_CONTESTO).join(" ") : PROMPT[lingua].fine;
    const testo = riempi(PROMPT[lingua].pulizia, { previous_context: prima, current_chunk: blocchi[i], next_context: dopo });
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

  // `lingua` è quella degli appunti; se la lezione è in un'altra (`da`), si chiede anche di tradurre
  appunti(blocco, i, totale, lingua, da = lingua) {
    const testo = riempi(PROMPT[lingua].appunti, { chunk_text: blocco, part_number: i + 1, total_parts: totale })
      + "\n\n" + PROMPT[lingua].appunti_extra + (da === lingua ? "" : "\n\n" + PROMPT[lingua].traduzione);
    return this.conRitenti(MODELLI.appunti, 5, `Appunti, blocco ${i + 1}`, async (m, chiave) => {
      const r = await this.inSottofondo(chiave, m, testo, { temperature: 0.3, top_p: 0.95, max_output_tokens: 65536, thinking_level: "high" });
      if (!r.trim()) throw new ErroreGemini("risposta vuota.", "altro");
      if (r.length > 500 && r.split("\n").length < 6) throw new ErroreGemini("testo senza a capo.", "altro");
      return r.trim();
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
