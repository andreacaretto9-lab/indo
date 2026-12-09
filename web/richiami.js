// Riconosce nel commento quando richiamare ("la richiamo giovedì", "tra una settimana").
// Copia fedele di src/boost/richiami.py: i casi in tests/casi_richiami.json valgono per entrambe.

const GIORNI = ['lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica'];
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre',
  'ottobre', 'novembre', 'dicembre'];
const NUMERI = { un: 1, uno: 1, una: 1, due: 2, tre: 3, quattro: 4, cinque: 5, sei: 6, sette: 7, otto: 8, nove: 9,
  dieci: 10, quindici: 15 };
const INTENTO = new RegExp(
  "richiam|ricontatt|risent|riscriv|ricontrol|chiam|scriv|sentir|contatt|aggiorn|ripass|passa|" +
  "fa(rà|r[aà])? sapere|far[aà] sapere|decid|pens|torna|risponde|ricordar|da sentire|follow", 'i');
// \b di JavaScript non conosce le lettere accentate: usiamo confini espliciti
const B = '(?<![\\p{L}\\d])';
const E = '(?![\\p{L}\\d])';
const re = (s) => new RegExp(s, 'iu');

const add = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const wd = (d) => (d.getDay() + 6) % 7; // lunedì = 0 come in Python

function dataValida(g, m, anno, oggi) {
  let d;
  if (anno) {
    let a = parseInt(anno, 10);
    if (a < 100) a += 2000;
    d = new Date(a, m - 1, g);
  } else {
    d = new Date(oggi.getFullYear(), m - 1, g);
    if (d <= oggi) d = new Date(oggi.getFullYear() + 1, m - 1, g);
  }
  if (d.getDate() !== g || d.getMonth() !== m - 1) return null; // 31/02 ecc.
  return d > oggi ? d : null;
}

export function trovaRichiamo(testo, oggiIn) {
  const oggi = new Date(oggiIn.getFullYear(), oggiIn.getMonth(), oggiIn.getDate());
  const t = String(testo || '').toLowerCase();
  if (!t.trim() || !INTENTO.test(t)) return null;

  if (re(B + 'dopodomani' + E).test(t)) return add(oggi, 2);
  if (re(B + 'domani' + E).test(t)) return add(oggi, 1);

  let m = t.match(re(B + '(?:tra|fra)\\s+(\\d+|' + Object.keys(NUMERI).join('|') + ')\\s+(giorn[oi]|settiman[ae]|mes[ei])' + E));
  if (m) {
    const n = /^\d+$/.test(m[1]) ? parseInt(m[1], 10) : NUMERI[m[1]];
    const u = m[2];
    return add(oggi, u.startsWith('giorn') ? n : u.startsWith('settiman') ? n * 7 : n * 30);
  }

  m = t.match(re(B + '(\\d{1,2})[/.-](\\d{1,2})(?:[/.-](\\d{2,4}))?' + E));
  if (m) {
    const d = dataValida(parseInt(m[1], 10), parseInt(m[2], 10), m[3], oggi);
    if (d) return d;
  }

  m = t.match(re(B + '(\\d{1,2})\\s+(' + MESI.join('|') + ')' + E));
  if (m) {
    const d = dataValida(parseInt(m[1], 10), MESI.indexOf(m[2]) + 1, null, oggi);
    if (d) return d;
  }

  if (re(B + 'fine mese' + E).test(t)) {
    const ultimo = new Date(oggi.getFullYear(), oggi.getMonth() + 1, 0);
    return ultimo > oggi ? ultimo : null;
  }

  for (let i = 0; i < GIORNI.length; i++) {
    const g = GIORNI[i].replace('ì', "[iì']?");
    m = t.match(re(B + g + '(\\s+prossimo|\\s+della\\s+prossima\\s+settimana)?' + E));
    if (m) {
      let avanti = ((i - wd(oggi)) % 7 + 7) % 7 || 7;
      if (m[1] && avanti < 7 && m[1].includes('settimana')) avanti += 7;
      return add(oggi, avanti);
    }
  }

  if (/settimana prossima|prossima settimana/.test(t)) return add(oggi, 7 - wd(oggi)); // lunedì prossimo
  return null;
}
