import express from 'express';
import { randomUUID } from 'node:crypto';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { z } from 'zod';
import { AuthorizationError } from './auth.js';
import { HOSPITALS, SERVICES, MODEL_VERSION } from './data.js';
import { envelope, forecast, queryData, report } from './analytics.js';

const forecastShape = {
  hospital_id: z.enum(/** @type {[string, ...string[]]} */ (HOSPITALS)),
  service: z.enum(/** @type {[string, ...string[]]} */ (SERVICES)),
  horizon_days: z.number().int().min(1).max(14).default(7),
  additional_beds: z.number().int().min(0).max(50).default(0),
  extra_discharges_per_day: z.number().int().min(0).max(10).default(0),
};
const inputSchema = z.object(forecastShape).strict();

/** @param {string} path @param {string} actor @param {string} requestId */
function createMcp(path, actor, requestId) {
  const server = new McpServer({ name: 'hospital-beds-synthetic-sas-demo', version: '1.0.0' },
    { instructions: 'Todas las herramientas son simulaciones con datos sinteticos. Nunca afirmar que se ejecuta SAS ni aconsejar altas clinicas. Descubrir tablas antes de consultar; indicar fecha de cierre y version del modelo.' });
  /**
   * @param {string} name
   * @param {string} description
   * @param {z.ZodRawShape} shape
   * @param {(args:any) => unknown} handler
   */
  function tool(name, description, shape, handler) {
    server.registerTool(name, { description, inputSchema: shape, annotations: {
      readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false,
    } }, async (/** @type {any} */ args) => {
      const start = Date.now();
      try {
        const result = { ...envelope(), request_id: requestId, result: await handler(args) };
        console.log(JSON.stringify({ event: 'tool_call', actor, request_id: requestId, tool: name, model_version: MODEL_VERSION, success: true, duration_ms: Date.now() - start }));
        return { content: [{ type: 'text', text: JSON.stringify(result) }], structuredContent: result };
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        console.error(JSON.stringify({ event: 'tool_call', actor, request_id: requestId, tool: name, success: false, error: message }));
        return { isError: true, content: [{ type: 'text', text: JSON.stringify({ ...envelope(), request_id: requestId, error: message }) }] };
      }
    });
  }
  tool('describe_demo', 'Descubre hospitales ficticios, servicios, tablas, campos, modulos y limitaciones antes de consultar. No hay datos de pacientes ni conexion a SAS.', {}, () => ({
    hospitals: HOSPITALS, services: SERVICES, history_days: 90,
    tables: { bed_history: 'date, hospital_id, service, staffed_beds, occupied_beds, admissions, discharges, occupancy_pct', data_dictionary: 'column_name, definition' },
    scoring: { module_id: 'bed-demand-demo', step_id: 'score', input_data: 'hospital_id, service, horizon_days (1-14; defecto 7), additional_beds (0-50), extra_discharges_per_day (0-10)' },
    reports: { report_id: 'bed-meeting-demo', formats: ['summary', 'csv'] },
    query: 'SQLite SELECT de solo lectura, no FedSQL. target=cas es una etiqueta de compatibilidad; no hay CAS. No usar punto y coma. Maximo 200 filas/pagina.',
    permissions: 'Requiere rol Entra Camas.Lector y permiso delegado Beds.Read. Todos los usuarios autorizados ven los mismos hospitales sinteticos; no replica las ACL de SAS ni filtra por centro.',
  }));
  tool('query_data', 'SIMULACION de query_data SAS: SQL SELECT de solo lectura sobre bed_history o data_dictionary (SQLite, no FedSQL). Consulta ingresos, altas y ocupacion historica. No modifica datos.', {
    query: z.string().min(1).max(8000), target: z.literal('cas').default('cas'),
    limit: z.number().int().min(1).max(200).default(100),
    start: z.number().int().min(0).max(10000).default(0),
  }, async args => ({ ...await queryData(path, args.query, args.limit, args.start), start: args.start, limit: args.limit, dialect: 'SQLite; no CAS ni FedSQL' }));
  tool('score_data', 'SIMULACION de puntuacion de un modulo publicado (prevision de ocupacion de camas). Prevision explicable y escenarios (camas extra, altas adicionales); NO entrena ni ejecuta SAS. input_data requiere hospital_id y service.', {
    module_id: z.literal('bed-demand-demo').default('bed-demand-demo'),
    step_id: z.literal('score').default('score'),
    input_data: inputSchema,
  }, args => forecast(path, args.input_data));
  tool('export_report', 'SIMULACION del parte diario de camas. Devuelve el contenido summary (Markdown) o csv dentro de la respuesta, no un enlace ni PDF. No exporta Visual Analytics.', {
    report_id: z.literal('bed-meeting-demo').default('bed-meeting-demo'),
    export_format: z.enum(['summary', 'csv']).default('summary'), ...forecastShape,
  }, args => {
    const result = forecast(path, args);
    const csv = ['date,expected_occupied_beds,staffed_beds,occupancy_pct,overflow_beds,risk',
      ...result.rows.map(r => [r.date, r.expected_occupied_beds, r.staffed_beds, r.occupancy_pct, r.overflow_beds, r.risk].join(','))].join('\r\n');
    return { filename: `DEMO-camas-${args.hospital_id}-${result.as_of}.${args.export_format === 'csv' ? 'csv' : 'md'}`,
      mime_type: args.export_format === 'csv' ? 'text/csv' : 'text/markdown',
      content: args.export_format === 'csv' ? csv : report(result),
      model_version: result.model_version, scenario: result.scenario };
  });
  return server;
}

/**
 * @param {{path:string, config:ReturnType<typeof import('./auth.js').loadConfig>,
 * verify:(token:string)=>Promise<import('jose').JWTPayload>}} options
 */
export function createApp({ path, config, verify }) {
  const app = express();
  app.disable('x-powered-by');
  app.get('/healthz', (_req, res) => res.json({ status: 'ok', ...envelope() }));
  const metadata = {
    resource: `${config.baseUrl}/mcp`,
    authorization_servers: [`https://login.microsoftonline.com/${config.tenant}/v2.0`],
    scopes_supported: [`api://${config.audience}/Beds.Read`],
    bearer_methods_supported: ['header'],
  };
  app.get(['/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/mcp'], (_req, res) => res.json(metadata));
  app.use('/mcp', async (req, res, next) => {
    const requestId = randomUUID();
    res.setHeader('X-Request-ID', requestId);
    const authorization = req.header('authorization') ?? '';
    try {
      if (!authorization.startsWith('Bearer ')) throw new Error('Bearer token requerido.');
      const payload = await verify(authorization.slice(7));
      res.locals.actor = payload.oid;
      res.locals.requestId = requestId;
      next();
    } catch (error) {
      const forbidden = error instanceof AuthorizationError;
      console.warn(JSON.stringify({ event: 'access_denied', request_id: requestId, status: forbidden ? 403 : 401 }));
      res.setHeader('WWW-Authenticate', `Bearer resource_metadata="${config.baseUrl}/.well-known/oauth-protected-resource", scope="api://${config.audience}/Beds.Read"`);
      res.status(forbidden ? 403 : 401).json({ error: forbidden ? 'insufficient_permissions' : 'invalid_token', request_id: requestId });
    }
  });
  app.use(express.json({ limit: '32kb' }));
  app.post('/mcp', async (req, res, next) => {
    const server = createMcp(path, res.locals.actor, res.locals.requestId);
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
    res.on('close', () => { void transport.close(); void server.close(); });
    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    } catch (error) { next(error); }
  });
  app.all('/mcp', (_req, res) => { res.status(405).setHeader('Allow', 'POST').json({ error: 'method_not_allowed' }); });
  /**
   * @param {any} error
   * @param {import('express').Request} _req
   * @param {import('express').Response} res
   * @param {import('express').NextFunction} _next
   */
  const errorHandler = (error, _req, res, _next) => {
    console.error(JSON.stringify({ event: 'http_error', request_id: res.locals.requestId, error: error instanceof Error ? error.message : String(error) }));
    const status = error?.status === 413 ? 413 : error?.status === 400 || error instanceof SyntaxError ? 400 : 500;
    if (!res.headersSent) res.status(status).json({ error: 'request_failed', request_id: res.locals.requestId });
  };
  app.use(errorHandler);
  return app;
}
