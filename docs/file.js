// Scelta dei file (singoli, più insieme o una cartella intera) e archivio .zip con i risultati.
const MEDIA = /\.(mp3|m4a|aac|wav|ogg|opus|flac|qta|mp4|mov|m4v|mkv|webm)$/i, TESTO = /\.(md|txt)$/i;
export const eTesto = (nome) => TESTO.test(nome);
export const base = (nome) => nome.replace(/\.[^.]+$/, "").replace(/_trascrizione$/, "");

// voci: [{file, cartella}]. Da una cartella si prendono registrazioni e trascrizioni fatte qui (*_trascrizione.md), non ogni
// .md che capita; un testo scelto a mano va sempre bene. Se c'è la trascrizione, la registrazione non si rifà.
export function filtra(voci, daCartella) {
  const buoni = voci.filter(({ file: { name: n } }) => !n.startsWith(".") && !/_appunti\.md$/i.test(n)
    && (MEDIA.test(n) || (TESTO.test(n) && (!daCartella || /_trascrizione\.(md|txt)$/i.test(n)))));
  const chiave = (v) => `${v.cartella}/${base(v.file.name)}`;
  const conTesto = new Set(buoni.filter((v) => eTesto(v.file.name)).map(chiave));
  return buoni.filter((v) => eTesto(v.file.name) || !conTesto.has(chiave(v)))
    .sort((a, b) => `${a.cartella}/${a.file.name}`.localeCompare(`${b.cartella}/${b.file.name}`, "it", { numeric: true }));
}

export const daInput = (lista) => [...lista].map((file) => ({ file, cartella: (file.webkitRelativePath || "").split("/").slice(0, -1).join("/") }));

export async function daTrascinamento(dt) {
  const radici = [...dt.items].map((i) => i.webkitGetAsEntry?.()).filter(Boolean);      // da leggere subito, prima di ogni attesa
  if (!radici.length) return { voci: daInput(dt.files), cartella: false };
  const voci = [];
  async function visita(e, cartella) {
    if (e.name.startsWith(".")) return;
    if (e.isFile) return void voci.push({ file: await new Promise((ok, no) => e.file(ok, no)), cartella });
    const lettore = e.createReader();
    for (;;) {                                                                          // al massimo 100 voci per volta
      const parte = await new Promise((ok, no) => lettore.readEntries(ok, no));
      if (!parte.length) break;
      for (const x of parte) await visita(x, cartella ? `${cartella}/${e.name}` : e.name);
    }
  }
  for (const r of radici) await visita(r, "");
  return { voci, cartella: radici.some((r) => r.isDirectory) };
}

const CRC = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
function crc32(b) { let c = 0xffffffff; for (const x of b) c = CRC[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

// .zip senza compressione (sono testi piccoli): [{nome, testo}] → Blob. Nomi in UTF-8, doppioni numerati.
export function zip(elementi) {
  const enc = new TextEncoder(), corpo = [], indice = [], usati = new Set();
  let pos = 0;
  for (const { nome, testo } of elementi) {
    let n = nome;
    for (let k = 2; usati.has(n); k++) n = nome.replace(/(\.[^.]+)?$/, ` (${k})$1`);
    usati.add(n);
    const nb = enc.encode(n), dati = enc.encode(testo), testa = new DataView(new ArrayBuffer(26));
    [[0, 20], [2, 0x0800], [4, 0], [6, 0], [8, 0x21]].forEach(([o, v]) => testa.setUint16(o, v, true));
    testa.setUint32(10, crc32(dati), true); testa.setUint32(14, dati.length, true); testa.setUint32(18, dati.length, true);
    testa.setUint16(22, nb.length, true);
    corpo.push(new Uint8Array([0x50, 0x4b, 3, 4]), testa.buffer, nb, dati);
    const coda = new DataView(new ArrayBuffer(14));                    // commento, disco, attributi, poi la posizione
    coda.setUint32(10, pos, true);
    indice.push(new Uint8Array([0x50, 0x4b, 1, 2, 20, 0]), testa.buffer, coda.buffer, nb);
    pos += 30 + nb.length + dati.length;
  }
  const lungo = indice.reduce((s, x) => s + x.byteLength, 0), fine = new DataView(new ArrayBuffer(22));
  fine.setUint32(0, 0x06054b50, true); fine.setUint16(8, elementi.length, true); fine.setUint16(10, elementi.length, true);
  fine.setUint32(12, lungo, true); fine.setUint32(16, pos, true);
  return new Blob([...corpo, ...indice, fine.buffer], { type: "application/zip" });
}
