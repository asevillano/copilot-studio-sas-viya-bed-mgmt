// Captura el tools/list del MCP de camas sin token: monta la app en local con un verificador simulado.
// Uso: node capturar_herramientas.mjs <salida.json>
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createDatabase } from '../../hospital-bed-mcp/src/data.js';
import { createApp } from '../../hospital-bed-mcp/src/app.js';

const out = resolve(process.argv[2] ?? 'tools.json');
const dir = mkdtempSync(join(tmpdir(), 'camas-tools-'));
const path = join(dir, 'beds.db');
createDatabase(path);
const config = { tenant: '00000000-0000-0000-0000-000000000000', audience: '00000000-0000-0000-0000-000000000000', baseUrl: 'http://localhost' };
const app = createApp({ path, config, verify: async () => ({ oid: 'capture-tools' }) });
const server = app.listen(0);
await new Promise(r => server.once('listening', r));
try {
  const res = await fetch(`http://localhost:${server.address().port}/mcp`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream', authorization: 'Bearer x' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list', params: {} }),
  });
  const body = await res.json();
  if (!body.result?.tools) throw new Error(`Respuesta inesperada: ${JSON.stringify(body)}`);
  writeFileSync(out, JSON.stringify({ tools: body.result.tools }, null, 2), 'utf8');
  console.log(`${body.result.tools.length} herramientas -> ${out}`);
} finally {
  server.closeAllConnections();
  server.close();
  rmSync(dir, { recursive: true, force: true });
}
