// Exporta a CSV los datos sinteticos que sirve el MCP para una fecha de cierre (as_of).
// Uso: node scripts/export-data.mjs [AAAA-MM-DD] [carpeta]   (por defecto, la as_of de /healthz del despliegue)
// Los datos son deterministas: misma as_of y mismo codigo => mismas filas que el servidor.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { createDatabase } from '../src/data.js';

let asOf = process.argv[2];
if (!asOf) {
  const { mcp_url } = JSON.parse(readFileSync(new URL('../deployment.json', import.meta.url), 'utf8'));
  asOf = (await (await fetch(mcp_url.replace(/\/mcp$/, '/healthz'))).json()).as_of;
}
const outDir = resolve(process.argv[3] ?? 'export');
mkdirSync(outDir, { recursive: true });

const tmp = mkdtempSync(join(tmpdir(), 'beds-export-'));
const dbPath = join(tmp, 'beds.db');
createDatabase(dbPath, asOf);
const db = new DatabaseSync(dbPath, { readOnly: true });

/** @param {unknown} v */
const cell = v => {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
};
/** @param {string} name @param {string} sql */
function exportTable(name, sql) {
  const statement = db.prepare(sql);
  const rows = /** @type {Record<string, unknown>[]} */ (statement.all());
  const columns = statement.columns().map(c => c.name);
  const lines = [columns.join(','), ...rows.map(r => columns.map(c => cell(r[c])).join(','))];
  const file = join(outDir, `${name}_${asOf}.csv`);
  writeFileSync(file, '\uFEFF' + lines.join('\r\n') + '\r\n', 'utf8');
  console.log(`${file}  (${rows.length} filas)`);
}

try {
  exportTable('bed_history', 'SELECT * FROM bed_history ORDER BY hospital_id, service, date');
  exportTable('data_dictionary', 'SELECT * FROM data_dictionary');
} finally {
  db.close();
  rmSync(tmp, { recursive: true, force: true });
}
console.log(`as_of=${asOf}`);
