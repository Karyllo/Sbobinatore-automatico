import { Gemini, dividi, insieme } from "./core.js?v=7adc70e2";
import { MODELLI, PROMPT } from "./config.js?v=7adc70e2";
import { apri, inBase64 } from "./audio.js?v=7adc70e2";
import { base, daInput, daTrascinamento, eTesto, filtra, zip } from "./file.js?v=7adc70e2";

const $ = (id) => document.getElementById(id);
// Solo per le prove sul proprio computer: /?prova passa da prove/server.py, che aggiunge la chiave da sé.
const PROVA = ["localhost", "127.0.0.1"].includes(location.hostname) && new URLSearchParams(location.search).has("prova");
let inParallelo = 3;
const campi = () => [...$("chiavi").children];
const chiavi = () => [...new Set(campi().flatMap((c) => c.value.trim().split(/[\s,;]+/)).filter(Boolean))];
function campo(valore = "") {
  const c = Object.assign(document.createElement("input"), { type: "password", autocomplete: "off", spellcheck: false, value: valore, disabled: PROVA,
    placeholder: PROVA ? "Prova locale: la chiave non serve" : campi().length ? `Chiave ${campi().length + 1}` : "Incolla la chiave" });
  c.setAttribute("aria-label", `Chiave Google ${campi().length + 1}`);
  c.addEventListener("input", pronto);
  $("chiavi").append(c);
  $("nota-chiavi").hidden = campi().length < 2;
  return c;
}
let controllo = null, schermo = null;
// una voce per file: {file, cartella, nome, stato, classe, testo, appunti, completa}
let coda = [], mostrata = null;

// ---------------------------------------------------------------- pezzi già fatti (IndexedDB)
const db = new Promise((ok) => {
  const r = indexedDB.open("sbobinatore", 1);
  r.onupgradeneeded = () => r.result.createObjectStore("pezzi");
  r.onsuccess = () => ok(r.result);
  r.onerror = () => ok(null);                    // es. navigazione privata: si lavora lo stesso, senza riprendere
});
async function nelDb(modo, fn) {
  const d = await db;
  if (!d) return undefined;
  return new Promise((ok) => {
    const r = fn(d.transaction("pezzi", modo).objectStore("pezzi"));
    r.onsuccess = () => ok(r.result);
    r.onerror = () => ok(undefined);
  });
}
async function impronta(...parti) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(parti.join("\u0000")));
  return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
}
async function unaVolta(chiave, fn) {
  const c = await impronta(...chiave), gia = await nelDb("readonly", (s) => s.get(c));
  if (gia !== undefined) return gia;
  const nuovo = await fn();
  await nelDb("readwrite", (s) => s.put(nuovo, c));
  return nuovo;
}

// ---------------------------------------------------------------- interfaccia
const ora = () => new Date().toLocaleTimeString("it-IT");
let ultimoSegno = 0;                              // quando si è mosso qualcosa: oltre 30 secondi si dice che si sta aspettando
function scrivi(t) { ultimoSegno = Date.now(); $("diario").textContent += `${ora()}  ${t}\n`; }
function messaggio(t, errore = false) { $("messaggio").textContent = t; $("messaggio").classList.toggle("errore", errore); if (t) scrivi(t); }
function passo(nome, fatti, totale, nota) {
  ultimoSegno = Date.now();
  const li = document.querySelector(`[data-passo=${nome}]`);
  li.className = totale && fatti >= totale ? "fatto" : "attivo";
  li.querySelector("progress").value = totale ? fatti / totale : 0;
  li.querySelector("i").textContent = nota ?? `${Math.floor(fatti)} di ${totale}`;
}
const minuti = (s) => { const m = Math.round(s / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : m ? `${m} min` : `${Math.round(s)} secondi`; };
function pronto() { $("avvia").disabled = !!controllo || !coda.some((v) => !v.completa) || !(PROVA || chiavi().length); }
function aggiungi(voci, daCartella) {
  if (controllo) return;
  const buone = filtra(voci, daCartella), chi = (v) => [v.cartella, v.file.name, v.file.size].join("|"), gia = new Set(coda.map(chi));
  for (const v of buone) if (!gia.has(chi(v))) coda.push({ ...v, nome: base(v.file.name), stato: "", classe: "" });
  if (!buone.length) { $("lavoro").hidden = false; messaggio("Qui non ho trovato registrazioni che so leggere.", true); } else if (!$("lavoro").hidden) messaggio("");
  disegna();
}
function disegna() {
  $("coda").hidden = !coda.length;
  $("coda").replaceChildren(...coda.map((v) => {
    const li = document.createElement("li"), nome = document.createElement("span"), stato = document.createElement("small"), b = document.createElement("button");
    li.className = `${v.classe} ${v === mostrata ? "scelto" : ""}`;
    nome.textContent = (v.cartella ? `${v.cartella}/` : "") + v.file.name;
    stato.textContent = v.stato || `${(v.file.size / 1e6).toFixed(1)} MB`;
    b.className = "link";
    if (v.appunti || v.testo) { b.textContent = "vedi"; b.onclick = () => mostra(v); } else { b.textContent = "togli"; b.disabled = !!controllo; b.onclick = () => { coda = coda.filter((x) => x !== v); disegna(); }; }
    li.append(nome, stato, b);
    return li;
  }));
  pronto();
}
function mostra(v) {
  mostrata = v;
  $("titolo").textContent = v.nome + (v.completa ? "" : v.appunti ? " (incompleti)" : " (solo la trascrizione)");
  $("anteprima").textContent = v.appunti || v.testo;
  $("scarica").hidden = $("pdf").hidden = !v.appunti;
  $("tutti").hidden = coda.filter((x) => x.appunti || x.testo).length < 2;
  $("risultato").hidden = false;
  disegna();
}
function scarica(nome, testo) {
  const a = document.createElement("a"), url = URL.createObjectURL(testo instanceof Blob ? testo : new Blob([testo], { type: "text/markdown" }));
  a.href = url; a.download = nome; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
async function tieniAcceso() { try { schermo = await navigator.wakeLock?.request("screen"); } catch { /* facoltativo */ } }

// ---------------------------------------------------------------- lavoro
async function trascrivi(g, lingua, file) {
  if (eTesto(file.name)) { passo("trascrizione", 1, 1, "già pronta"); return file.text(); }
  passo("trascrizione", 0, 1, "leggo il file…");
  const audio = await apri(file), n = audio.pezzi.length;
  scrivi(`Durata ${minuti(audio.durata)}, ${n} ${n === 1 ? "pezzo" : "pezzi"}.`);
  const quota = new Array(n).fill(0);           // avanzamento di ogni pezzo: metà preparazione, metà trascrizione
  const segna = () => passo("trascrizione", quota.reduce((a, b) => a + b, 0), n, `${quota.filter((q) => q === 1).length} di ${n}`);
  segna();
  let fila = Promise.resolve();                 // l'audio si prepara un pezzo alla volta, le richieste vanno insieme
  const firma = [file.name, file.size, file.lastModified, lingua, MODELLI.trascrizione[0]];
  const esiti = await insieme(audio.pezzi, inParallelo, async ([da, a], i) => {
    const testo = await unaVolta(["trascrizione", ...firma, da, a], async () => {
      g.segnale.throwIfAborted();
      const turno = fila.catch(() => {}).then(() => { g.segnale.throwIfAborted(); return audio.pezzo(i, (p) => { quota[i] = p / 2; segna(); }); });
      fila = turno;
      const { blob, mime } = await turno;
      scrivi(`Parte ${i + 1}: audio pronto, ${(blob.size / 1e6).toFixed(1)} MB.`);
      return g.trascrivi(await inBase64(blob), mime, lingua, `Trascrizione, parte ${i + 1}`);
    });
    quota[i] = 1; segna();
    if (i < n - 1 && testo.split(/\s+/).length < (a - da) * 40 / 60) scrivi(`Parte ${i + 1}: poche parole. Normale se c'era una pausa.`);
    return testo;
  });
  const guasto = esiti.find((e) => e.errore);
  if (guasto) throw guasto.errore;              // senza un pezzo di trascrizione gli appunti avrebbero un buco: ci si ferma
  const tutto = esiti.map((e) => e.ok).filter(Boolean).join("\n\n");
  if (!tutto) throw new Error("Nel file non si sente nessuno parlare.");
  return tutto;
}

async function lavora(v, g, lingua, scrittura) {
  const testo = v.testo ??= await trascrivi(g, lingua, v.file);
  passo("trascrizione", 1, 1, "fatta");

  const blocchi = dividi(testo), n = blocchi.length;
  if (!n) throw new Error("La trascrizione è vuota.");
  let fatti = 0;
  passo("pulizia", 0, n);
  const puliti = await insieme(blocchi, inParallelo, async (b, i) => {
    const r = await unaVolta(["pulizia", lingua, MODELLI.pulizia, PROMPT[lingua].pulizia, blocchi[i - 1] ?? "", b, blocchi[i + 1] ?? ""], () => g.pulisci(blocchi, i, lingua));
    passo("pulizia", ++fatti, n);
    return r;
  });
  const rotto = puliti.find((e) => e.errore);
  if (rotto) throw rotto.errore;

  fatti = 0;
  passo("appunti", 0, n);
  const esiti = await insieme(puliti, inParallelo, async ({ ok: b }, i) => {
    g.segnale.throwIfAborted();
    const r = await unaVolta(["appunti", scrittura === lingua ? lingua : `${lingua}>${scrittura}`, MODELLI.appunti[0], PROMPT[scrittura].appunti, b, i, n], () => g.appunti(b, i, n, scrittura, lingua));
    passo("appunti", ++fatti, n);
    return r;
  });
  controllo.signal.throwIfAborted();
  const mancanti = esiti.filter((e) => e.errore);
  v.appunti = esiti.map((e, i) => e.errore ? `> ⚠️ Manca la parte ${i + 1}: ${e.errore.message}` : e.ok).join("\n\n---\n\n") + "\n";
  v.completa = !mancanti.length;
  if (mancanti.length) throw Object.assign(new Error(`Mancano ${mancanti.length} parti su ${n}. ${mancanti[0].errore.message}`), { tipo: mancanti[0].errore.tipo });
}

async function avvia() {
  controllo = new AbortController();
  const lingua = $("lingua").value, scrittura = $("scrittura").value || lingua, mie = chiavi();
  inParallelo = Math.min(3 * Math.max(1, mie.length), 6);
  $("lavoro").hidden = false; $("ferma").hidden = false; $("diario").textContent = "";
  messaggio(""); tieniAcceso();
  const orologio = setInterval(() => {
    const s = Math.round((Date.now() - ultimoSegno) / 1000);
    $("attesa").textContent = s < 30 ? "" : `Aspetto la risposta di Google da ${s < 90 ? `${s} secondi` : `${Math.round(s / 60)} minuti`}. È normale: può volerci qualche minuto a blocco.`;
  }, 1000);
  if (!PROVA) {
    localStorage.removeItem("sbobinatore-chiave");
    ($("ricorda").checked ? localStorage : sessionStorage).setItem("sbobinatore-chiave", mie.join("\n"));
  }
  // uno solo per tutta la coda: ricorda i modelli che oggi hanno finito la quota
  const g = new Gemini({ chiavi: mie, segnale: controllo.signal, avvisa: scrivi, ...(PROVA ? { chiavi: [""], base: "/google" } : {}) });
  const lavori = coda.filter((v) => !v.completa);
  let fatte = 0, stop = "";
  for (const [i, v] of lavori.entries()) {
    document.querySelectorAll("[data-passo]").forEach((li) => { li.className = ""; li.querySelector("progress").value = 0; li.querySelector("i").textContent = ""; });
    $("attuale").textContent = lavori.length > 1 ? `Lezione ${i + 1} di ${lavori.length}: ${v.nome}` : v.nome;
    scrivi(`— ${v.file.name}`);
    v.stato = "in corso…"; v.classe = ""; disegna();
    try {
      await lavora(v, g, lingua, scrittura);
      v.stato = "fatta"; fatte++;
      mostra(v);
    } catch (e) {
      const fermato = controllo.signal.aborted;
      scrivi(fermato ? "Fermato." : e.message);
      v.stato = fermato ? "fermata" : v.appunti ? "incompleta" : "non riuscita"; v.classe = "errore";
      if (v.testo) mostra(v);                                        // la trascrizione c'è già: non va persa
      if (fermato) stop = "Fermato. Quello che era già fatto resta salvato in questo browser.";
      else if (e.tipo === "quota" || e.tipo === "chiave" || e.tipo === "modello") stop = e.message;      // vale anche per le altre lezioni
      else v.perche = e.message;
      if (stop) break;
    }
  }
  const guaste = lavori.filter((v) => v.perche && !v.completa);
  if (stop) messaggio(stop, !controllo.signal.aborted);
  else if (guaste.length) messaggio(`${fatte ? `${fatte} ${fatte === 1 ? "lezione pronta" : "lezioni pronte"}. ` : ""}${guaste[0].nome}: ${guaste[0].perche} Premi di nuovo «Crea gli appunti» per riprovare: si rifà solo quello che manca.`, true);
  else messaggio(fatte > 1 ? `Finito: ${fatte} lezioni pronte.` : "Finito.");
  lavori.forEach((v) => delete v.perche);
  clearInterval(orologio); $("attesa").textContent = "";
  controllo = null; $("ferma").hidden = true; $("attuale").textContent = "";
  schermo?.release().catch(() => {}); schermo = null; disegna();
}

// ---------------------------------------------------------------- eventi
const lingue = () => Object.entries(PROMPT).map(([sigla, l]) => new Option(l.nome, sigla));
$("lingua").replaceChildren(...lingue());
$("scrittura").replaceChildren(new Option("La stessa della lezione", ""), ...lingue());
for (const k of (localStorage.getItem("sbobinatore-chiave") ?? sessionStorage.getItem("sbobinatore-chiave") ?? "").split("\n")) campo(k);
$("altra").hidden = PROVA;
$("altra").addEventListener("click", () => campo().focus());
$("ricorda").checked = !!localStorage.getItem("sbobinatore-chiave");
for (const [id, cartella] of [["file", false], ["cartella", true]])
  $(id).addEventListener("change", (e) => { aggiungi(daInput(e.target.files), cartella); e.target.value = ""; });
$("scegli-cartella").addEventListener("click", () => $("cartella").click());
for (const t of ["dragover", "drop"]) document.addEventListener(t, (e) => e.preventDefault());
$("zona").addEventListener("dragover", () => $("zona").classList.add("sopra"));
$("zona").addEventListener("dragleave", () => $("zona").classList.remove("sopra"));
document.addEventListener("drop", async (e) => { $("zona").classList.remove("sopra"); const { voci, cartella } = await daTrascinamento(e.dataTransfer); aggiungi(voci, cartella); });
$("avvia").addEventListener("click", avvia);
$("ferma").addEventListener("click", () => controllo?.abort(new Error("fermato")));
$("scarica").addEventListener("click", () => scarica(`${mostrata.nome}_appunti${mostrata.completa ? "" : "_INCOMPLETO"}.md`, mostrata.appunti));
// PDF: una scheda a parte, slegata da questa (noopener), così la finestra di stampa non ferma il lavoro in corso qui
const daStampare = new Map(), canale = new BroadcastChannel("sbobinatore-stampa");
canale.onmessage = (e) => { const d = daStampare.get(e.data?.chiedo); if (d) canale.postMessage({ per: e.data.chiedo, ...d }); };
$("pdf").addEventListener("click", () => {
  const id = crypto.randomUUID(), a = document.createElement("a");
  daStampare.set(id, { titolo: `${mostrata.nome}_appunti${mostrata.completa ? "" : "_INCOMPLETO"}`, testo: mostrata.appunti });
  a.href = `stampa.html#${id}`; a.target = "_blank"; a.rel = "noopener"; a.click();
});
$("scarica-testo").addEventListener("click", () => scarica(`${mostrata.nome}_trascrizione.md`, mostrata.testo));
$("tutti").addEventListener("click", () => scarica("appunti.zip", zip(coda.flatMap((v) => {
  const dove = (v.cartella ? `${v.cartella}/` : "") + v.nome;
  return [v.appunti && { nome: `${dove}_appunti${v.completa ? "" : "_INCOMPLETO"}.md`, testo: v.appunti }, v.testo && { nome: `${dove}_trascrizione.md`, testo: v.testo }].filter(Boolean);
}))));
$("pulisci").addEventListener("click", async () => {
  if (controllo) return;
  localStorage.removeItem("sbobinatore-chiave"); sessionStorage.removeItem("sbobinatore-chiave");
  await nelDb("readwrite", (s) => s.clear());
  $("chiavi").replaceChildren(); campo(); $("ricorda").checked = false; $("pulisci").textContent = "Cancellato."; pronto();
});
window.addEventListener("beforeunload", (e) => { if (controllo) e.preventDefault(); });
document.addEventListener("visibilitychange", () => { if (controllo && !document.hidden) tieniAcceso(); });
pronto();
