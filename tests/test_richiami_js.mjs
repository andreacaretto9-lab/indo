// node tests/test_richiami_js.mjs — stessi casi della versione Python
import { readFileSync } from 'node:fs';
import { trovaRichiamo } from '../web/richiami.js';

const dati = JSON.parse(readFileSync(new URL('./casi_richiami.json', import.meta.url), 'utf8'));
const [a, m, g] = dati.oggi.split('-').map(Number);
const oggi = new Date(a, m - 1, g);
const iso = (d) => d && `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
let ko = 0;
for (const [testo, atteso] of dati.casi) {
  const r = iso(trovaRichiamo(testo, oggi)) ?? null;
  if (r !== atteso) { ko++; console.log(`KO  "${testo}": atteso ${atteso}, ottenuto ${r}`); }
}
console.log(`${dati.casi.length - ko}/${dati.casi.length} casi ok`);
process.exit(ko ? 1 : 0);
