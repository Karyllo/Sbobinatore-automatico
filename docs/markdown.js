// Da Markdown a HTML, per il PDF: solo quello che gli appunti usano davvero. Tutto il testo viene reso innocuo (niente HTML dal modello).
const innocuo = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export function inHtml(md) {
  const messi = [];                                                     // codice e formule: si tolgono prima e si rimettono alla fine
  const metti = (html) => `\u0001${messi.push(html) - 1}\u0002`;
  const formula = (t, blocco) => metti(blocco ? `<span class="blocco">\\[${innocuo(t.trim())}\\]</span>` : `\\(${innocuo(t.trim())}\\)`);
  const testo = md.replace(/\r\n?/g, "\n").replace(/[\u0001\u0002]/g, "").replace(/^---\n[\s\S]*?\n---\n/, "")
    .replace(/^```[^\n]*\n([\s\S]*?)^```[ \t]*$/gm, (_, c) => `\n\n${metti(`<pre>${innocuo(c)}</pre>`)}\n\n`)
    .replace(/`([^`\n]+)`/g, (_, c) => metti(`<code>${innocuo(c)}</code>`))
    .replace(/\\\$/g, () => metti("$"))
    // una formula non attraversa mai una riga vuota: un $ dimenticato rovina al massimo il suo paragrafo
    .replace(/\$\$((?:(?!\n[ \t>]*\n)[^$])+)\$\$/g, (_, f) => formula(f.replace(/^[ \t]*>[ \t]?/gm, ""), true))
    .replace(/\\\[((?:(?!\n[ \t]*\n)[\s\S])+?)\\\]/g, (_, f) => formula(f, true))
    .replace(/\\\(((?:(?!\n[ \t]*\n)[\s\S])+?)\\\)/g, (_, f) => formula(f, false))
    .replace(/\$((?:(?!\n[ \t]*\n)[^$])+)\$/g, (_, f) => formula(f, false));

  const riga = (t) => innocuo(t)
    .replace(/\*\*\*(\S(?:[^*]*\S)?)\*\*\*/g, "<strong><em>$1</em></strong>")
    .replace(/\*\*(\S(?:.*?\S)?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(\S(?:[^*]*\S)?)\*/g, "<em>$1</em>")
    .replace(/(^|[^\p{L}\p{N}_])_(\S(?:[^_]*\S)?)_(?![\p{L}\p{N}_])/gu, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, "$1 ($2)");
  const celle = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => riga(c.trim()));
  const VOCE = /^(\s*)(?:[-*+]|(\d+)[.)])\s+(.*)$/;

  function blocchi(righe) {
    const fuori = [];
    let p = [];
    const chiudi = () => { if (p.length) fuori.push(`<p>${riga(p.join("\n"))}</p>`); p = []; };
    for (let i = 0; i < righe.length; i++) {
      const r = righe[i], t = r.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*$/);
      if (!r.trim()) chiudi();
      else if (t) { chiudi(); fuori.push(`<h${t[1].length}>${riga(t[2])}</h${t[1].length}>`); }
      else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(r)) { chiudi(); fuori.push("<hr>"); }
      else if (/^\s*>/.test(r)) {
        chiudi();
        const dentro = [];
        while (i < righe.length && /^\s*>/.test(righe[i])) dentro.push(righe[i++].replace(/^\s*>\s?/, ""));
        i--;
        fuori.push(`<blockquote>${blocchi(dentro)}</blockquote>`);
      } else if (r.includes("|") && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(righe[i + 1] ?? "") && righe[i + 1].includes("|")) {
        chiudi();
        const testa = celle(r), corpo = [];
        for (i += 2; i < righe.length && righe[i].includes("|") && righe[i].trim(); i++) corpo.push(celle(righe[i]));
        i--;
        fuori.push(`<table><thead><tr>${testa.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${corpo.map((x) => `<tr>${x.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
      } else if (VOCE.test(r)) {
        chiudi();
        const [, rientro, numero] = r.match(VOCE), voci = [];
        for (; i < righe.length; i++) {
          const v = righe[i].match(VOCE);
          if (v && v[1].length <= rientro.length) { if (!!v[2] !== !!numero || v[1].length < rientro.length) break; voci.push([v[3]]); continue; }
          if (!righe[i].trim()) {                                       // riga vuota: la lista continua se dopo c'è un'altra voce o testo rientrato
            const dopo = righe.slice(i + 1).find((x) => x.trim()), d = dopo?.match(VOCE);
            if (!dopo || !(d ? d[1].length >= rientro.length && (d[1].length > rientro.length || !!d[2] === !!numero) : /^\s{2,}/.test(dopo))) break;
          } else if (!v && !/^\s{2,}/.test(righe[i]) && (!righe[i - 1].trim() || /^\s{0,3}#{1,6}\s/.test(righe[i]))) break;
          voci.at(-1).push(righe[i].replace(new RegExp(`^\\s{0,${rientro.length + (numero ? numero.length + 2 : 2)}}`), ""));
        }
        i--;
        const tag = numero ? "ol" : "ul";
        fuori.push(`<${tag}${numero > 1 ? ` start="${numero}"` : ""}>${voci.map((v) => `<li>${blocchi(v).replace(/^<p>([\s\S]*?)<\/p>/, "$1")}</li>`).join("")}</${tag}>`);
      } else p.push(r);
    }
    chiudi();
    return fuori.join("\n");
  }
  let html = blocchi(testo.split("\n"));
  for (let k = 0; k < 3 && html.includes("\u0001"); k++) html = html.replace(/\u0001(\d+)\u0002/g, (_, n) => messi[n]);   // codice dentro una formula e simili
  return html.replace(/<p>(<pre>[\s\S]*?<\/pre>)<\/p>/g, "$1");
}
