// Pagina degli appunti pronti da stampare o salvare in PDF. Il testo arriva dalla scheda principale, che resta aperta.
// Il PDF lo fa il browser: testo vero, che si cerca e si copia, e formule nitide. Niente server.
import { inHtml } from "./markdown.js?v=7adc70e2";
const $ = (id) => document.getElementById(id);

let mathjax;
function caricaMathJax() {
  return mathjax ??= new Promise((ok, no) => {
    window.MathJax = {
      tex: { inlineMath: [["\\(", "\\)"]], displayMath: [["\\[", "\\]"]] },
      options: { enableMenu: false, enableAssistiveMml: false },
      startup: { typeset: false, ready() { window.MathJax.startup.defaultReady(); window.MathJax.startup.promise.then(ok, no); } },
    };
    const s = document.createElement("script");
    s.src = "lib/mathjax/tex-chtml-full.js";
    s.onerror = () => no(new Error("Non riesco a caricare le formule."));
    document.head.append(s);
  });
}

export async function componi(titolo, testo) {
  document.title = titolo;                                    // il browser lo propone come nome del PDF
  $("foglio").innerHTML = `<h1></h1>${inHtml(testo)}`;
  $("foglio").querySelector("h1").textContent = titolo.replace(/_/g, " ");
  await caricaMathJax();
  await window.MathJax.typesetPromise([$("foglio")]);
  await document.fonts.ready;
  // una formula più larga del foglio in stampa verrebbe tagliata: si rimpicciolisce quanto basta
  for (const f of document.querySelectorAll("mjx-container")) {
    const spazio = f.closest(".blocco, p, li, td, th, blockquote, h2, h3, h4, article"), m = f.querySelector("mjx-math");
    const largo = m.getBoundingClientRect().width, max = spazio.clientWidth;
    if (max && largo > max) f.style.fontSize = `${Math.floor(parseFloat(getComputedStyle(f).fontSize) * 100 * max / largo) / 100 - .1}px`;
  }
}

async function avvia() {
  const id = location.hash.slice(1), canale = new BroadcastChannel("sbobinatore-stampa");
  const dati = await new Promise((ok) => {
    const t = setTimeout(() => ok(null), 5000);
    canale.onmessage = (e) => { if (e.data?.per === id) { clearTimeout(t); ok(e.data); } };
    canale.postMessage({ chiedo: id });
  });
  canale.close();
  if (!dati) { $("stato").textContent = "Non trovo gli appunti: torna alla scheda dello sbobinatore e premi di nuovo «Salva in PDF»."; return; }
  try { await componi(dati.titolo, dati.testo); } catch (e) { $("stato").textContent = `Qualcosa non va: ${e.message}`; return; }
  $("stato").textContent = "Nella finestra di stampa scegli «Salva come PDF». In Safari: File, poi Esporta come PDF.";
  $("salva").disabled = false;
  $("salva").onclick = () => window.print();
  window.print();
}
if (location.hash.length > 1) avvia();
