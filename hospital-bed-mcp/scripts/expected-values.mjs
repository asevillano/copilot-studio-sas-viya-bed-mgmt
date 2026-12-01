// Cifras esperadas del guion de demo para la fecha de cierre (as_of) del servidor.
// Uso: node scripts/expected-values.mjs [AAAA-MM-DD]   (por defecto, la de /healthz del despliegue)
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { addDays, createDatabase, HOSPITALS, SERVICES } from '../src/data.js';
import { forecast } from '../src/analytics.js';

let asOf = process.argv[2];
if (!asOf) {
  const { mcp_url } = JSON.parse(readFileSync(new URL('../deployment.json', import.meta.url), 'utf8'));
  asOf = (await (await fetch(mcp_url.replace(/\/mcp$/, '/healthz'))).json()).as_of;
}
const dir = mkdtempSync(join(tmpdir(), 'beds-expected-'));
const path = join(dir, 'beds.db');
createDatabase(path, asOf);
const run = (hospital_id, service, additional_beds = 0, extra_discharges_per_day = 0) =>
  forecast(path, { hospital_id, service, horizon_days: 7, additional_beds, extra_discharges_per_day }).rows;
const pct = (/** @type {ReturnType<typeof run>} */ rows) => rows.map(r => `${r.occupancy_pct}% ${r.risk}`).join(' · ');

console.log(`Fecha de cierre (as_of): ${asOf}\n`);
console.log('Paso 1 - Panorama 7 dias (max % / dias alto / dias medio):');
for (const h of HOSPITALS) for (const s of SERVICES) {
  const rows = run(h, s);
  console.log(`  ${h} ${s.padEnd(16)} ${Math.max(...rows.map(r => r.occupancy_pct))}% / ${rows.filter(r => r.risk === 'alto').length} / ${rows.filter(r => r.risk === 'medio').length}`);
}
console.log('\nPaso 2 - HOSP-ALI Medicina Interna, base:');
for (const r of run('HOSP-ALI', 'Medicina Interna')) console.log(`  ${r.date}  ${r.expected_occupied_beds}/${r.staffed_beds} camas  ${r.occupancy_pct}%  ${r.risk}`);
const db = new DatabaseSync(path, { readOnly: true });
const sql = `SELECT hospital_id, ROUND(AVG(occupancy_pct),1) AS media FROM bed_history
  WHERE service='Medicina Interna' AND date > ? AND date <= ? GROUP BY hospital_id ORDER BY hospital_id`;
const last = db.prepare(sql).all(addDays(asOf, -14), asOf);
const prev = db.prepare(sql).all(addDays(asOf, -28), addDays(asOf, -14));
db.close();
console.log('\nPaso 3 - Medicina Interna, ocupacion media (14 dias previos -> ultimos 14 dias):');
for (const [i, r] of last.entries()) console.log(`  ${r.hospital_id}  ${prev[i].media}% -> ${r.media}%`);
console.log('\nPaso 4 - Escenarios HOSP-ALI Medicina Interna (dia 1 ... dia 7):');
for (const [b, d] of [[6, 0], [0, 2], [6, 2]]) console.log(`  +${b} camas, +${d} altas/dia: ${pct(run('HOSP-ALI', 'Medicina Interna', b, d))}`);
rmSync(dir, { recursive: true, force: true });
