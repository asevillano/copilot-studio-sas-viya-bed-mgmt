import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { generateKeyPair, SignJWT } from 'jose';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { createDatabase } from '../src/data.js';
import { createVerifier, loadConfig } from '../src/auth.js';
import { createApp } from '../src/app.js';

const TENANT = '11111111-1111-4111-8111-111111111111';
const API = '22222222-2222-4222-8222-222222222222';
/** @type {string} */ let dir;
/** @type {import('node:http').Server} */ let server;
/** @type {string} */ let baseUrl;
/** @type {CryptoKey} */ let privateKey;

/** @param {Record<string, unknown>} [overrides] */
async function token(overrides = {}) {
  return new SignJWT({ ver: '2.0', tid: TENANT, oid: '33333333-3333-4333-8333-333333333333',
    scp: 'Beds.Read', roles: ['Camas.Lector'], ...overrides })
    .setProtectedHeader({ alg: 'RS256' }).setIssuer(`https://login.microsoftonline.com/${TENANT}/v2.0`)
    .setAudience(API).setIssuedAt().setExpirationTime('5m').sign(privateKey);
}

/** @param {string} bearer */
async function connect(bearer) {
  const client = new Client({ name: 'test', version: '1.0.0' });
  await client.connect(new StreamableHTTPClientTransport(new URL(`${baseUrl}/mcp`),
    { requestInit: { headers: { Authorization: `Bearer ${bearer}` } } }));
  return client;
}

/** @param {any} result */
const parse = result => JSON.parse(result.content[0].text);

before(async () => {
  dir = mkdtempSync(join(tmpdir(), 'beds-test-'));
  const path = join(dir, 'beds.db');
  createDatabase(path, '2026-11-19');
  const keys = await generateKeyPair('RS256');
  privateKey = keys.privateKey;
  const config = loadConfig({ ENTRA_TENANT_ID: TENANT, ENTRA_API_CLIENT_ID: API, PUBLIC_BASE_URL: 'http://localhost' });
  server = createApp({ path, config, verify: createVerifier(config, keys.publicKey) }).listen(0);
  await new Promise(resolve => server.once('listening', resolve));
  baseUrl = `http://127.0.0.1:${/** @type {import('node:net').AddressInfo} */ (server.address()).port}`;
});

after(() => {
  server.closeAllConnections();
  server.close();
  rmSync(dir, { recursive: true, force: true });
});

test('rechaza peticiones sin token con 401 y metadatos de recurso protegido', async () => {
  const res = await fetch(`${baseUrl}/mcp`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' });
  assert.equal(res.status, 401);
  assert.match(res.headers.get('www-authenticate') ?? '', /resource_metadata=/);
});

test('rechaza con 403 a un usuario sin rol Camas.Lector o sin scope', async () => {
  for (const claims of [{ roles: [] }, { scp: 'User.Read' }]) {
    const res = await fetch(`${baseUrl}/mcp`, { method: 'POST',
      headers: { authorization: `Bearer ${await token(claims)}`, 'content-type': 'application/json' }, body: '{}' });
    assert.equal(res.status, 403);
  }
});

test('rechaza tokens de otro tenant', async () => {
  const res = await fetch(`${baseUrl}/mcp`, { method: 'POST',
    headers: { authorization: `Bearer ${await token({ tid: '99999999-9999-4999-8999-999999999999' })}`, 'content-type': 'application/json' }, body: '{}' });
  assert.equal(res.status, 401);
});

test('lista solo herramientas de lectura', async () => {
  const client = await connect(await token());
  const { tools } = await client.listTools();
  assert.deepEqual(tools.map(t => t.name).sort(), ['describe_demo', 'export_report', 'query_data', 'score_data']);
  assert.ok(tools.every(t => t.annotations?.readOnlyHint === true && !t.name.startsWith('catalog_')));
  await client.close();
});

test('query_data devuelve filas sinteticas y bloquea escrituras', async () => {
  const client = await connect(await token());
  const ok = parse(await client.callTool({ name: 'query_data', arguments: {
    query: "SELECT hospital_id, SUM(admissions) AS ingresos FROM bed_history WHERE service='Medicina Interna' GROUP BY hospital_id ORDER BY hospital_id" } }));
  assert.equal(ok.synthetic, true);
  assert.equal(ok.result.rows.length, 3);
  for (const query of ['DELETE FROM bed_history', 'SELECT 1; DROP TABLE bed_history', "SELECT load_extension('x')"]) {
    const bad = await client.callTool({ name: 'query_data', arguments: { query } });
    assert.equal(bad.isError, true, query);
  }
  const slow = await client.callTool({ name: 'query_data', arguments: {
    query: 'WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT max(x) FROM n' } });
  assert.equal(slow.isError, true);
  assert.match(parse(slow).error, /2 segundos/);
  await client.close();
});

test('score_data aplica valores por defecto y el escenario reduce la ocupacion', async () => {
  const client = await connect(await token());
  const base = parse(await client.callTool({ name: 'score_data', arguments: {
    input_data: { hospital_id: 'HOSP-VAL', service: 'Medicina Interna' } } })).result;
  const plan = parse(await client.callTool({ name: 'score_data', arguments: {
    input_data: { hospital_id: 'HOSP-VAL', service: 'Medicina Interna', additional_beds: 6, extra_discharges_per_day: 2 } } })).result;
  assert.equal(base.rows.length, 7);
  assert.equal(base.as_of, '2026-11-19');
  assert.equal(base.rows[0].date, '2026-11-20');
  assert.ok(plan.rows[6].occupancy_pct < base.rows[6].occupancy_pct);
  assert.equal(plan.rows[6].staffed_beds, base.rows[6].staffed_beds + 6);
  const bad = await client.callTool({ name: 'score_data', arguments: { input_data: { hospital_id: 'HOSP-X', service: 'UCI' } } });
  assert.equal(bad.isError, true);
  await client.close();
});

test('export_report devuelve el parte en Markdown y CSV', async () => {
  const client = await connect(await token());
  const md = parse(await client.callTool({ name: 'export_report', arguments: { hospital_id: 'HOSP-ALI', service: 'UCI' } })).result;
  assert.equal(md.mime_type, 'text/markdown');
  assert.match(md.content, /Parte de camas - DEMO/);
  const csv = parse(await client.callTool({ name: 'export_report', arguments: { hospital_id: 'HOSP-ALI', service: 'UCI', export_format: 'csv', horizon_days: 3 } })).result;
  assert.equal(csv.content.split('\r\n').length, 4);
  await client.close();
});
