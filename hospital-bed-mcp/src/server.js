import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createDatabase } from './data.js';
import { createVerifier, loadConfig } from './auth.js';
import { createApp } from './app.js';

const config = loadConfig(process.env);
const directory = mkdtempSync(join(tmpdir(), 'hospital-demo-'));
const path = join(directory, 'beds.db');
createDatabase(path);
const app = createApp({ path, config, verify: createVerifier(config) });
const server = app.listen(Number(process.env.PORT ?? 8080), '0.0.0.0', () => {
  console.log(JSON.stringify({ event: 'listening', port: process.env.PORT ?? 8080, synthetic: true }));
});
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.once(signal, () => {
    server.close(() => { rmSync(directory, { recursive: true }); process.exit(0); });
    setTimeout(() => process.exit(1), 10000).unref();
  });
}
