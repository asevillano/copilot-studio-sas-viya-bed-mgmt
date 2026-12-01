import { spawn } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';
import { fileURLToPath } from 'node:url';
import { addDays, MODEL_VERSION, NOTICE, SNAPSHOT_DATE } from './data.js';

const MAX_CONCURRENT_QUERIES = 4;
let runningQueries = 0;

/** @param {string} path @param {string} query @param {number} limit @param {number} start */
export async function queryData(path, query, limit, start) {
  if (query.length > 8000 || !/^\s*(SELECT|WITH)\b/i.test(query) ||
      /;|--|\/\*|\b(load_extension|readfile|writefile)\s*\(/i.test(query)) {
    throw new Error('Solo una sentencia SELECT o WITH de lectura, sin comentarios ni punto y coma; maximo 8000 caracteres.');
  }
  if (runningQueries >= MAX_CONCURRENT_QUERIES) throw new Error('Servidor ocupado: demasiadas consultas simultaneas. Reintentar en unos segundos.');
  runningQueries++;
  try {
    return await runWorker(path, query, limit, start);
  } finally {
    runningQueries--;
  }
}

/** @param {string} path @param {string} query @param {number} limit @param {number} start */
function runWorker(path, query, limit, start) {
  return new Promise((resolve, reject) => {
    // A separate process because SQLite native loops ignore worker.terminate(); SIGKILL always works.
    const child = spawn(process.execPath, ['--max-old-space-size=64', fileURLToPath(new URL('./query-worker.js', import.meta.url))], {
      stdio: ['pipe', 'pipe', 'ignore'], env: {}, windowsHide: true,
    });
    let output = '';
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; child.kill('SIGKILL'); }, 2000);
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', chunk => {
      output += chunk;
      if (output.length > 2_000_000) child.kill('SIGKILL');
    });
    child.once('error', error => { clearTimeout(timer); reject(error); });
    child.once('close', code => {
      clearTimeout(timer);
      if (timedOut) return reject(new Error('Consulta cancelada: supera el limite de 2 segundos.'));
      try {
        const result = JSON.parse(output);
        if (result.error) reject(new Error(result.error));
        else resolve(result);
      } catch {
        reject(new Error(`Proceso SQL terminado sin resultado (codigo ${code}).`));
      }
    });
    child.stdin.end(JSON.stringify({ path, query, limit, start }));
  });
}

/** @param {string} path @param {string} hospital @param {string} service */
function history(path, hospital, service) {
  const db = new DatabaseSync(path, { readOnly: true });
  try {
    return /** @type {{date:string, staffed_beds:number, occupied_beds:number, admissions:number, discharges:number}[]} */ (
      db.prepare('SELECT * FROM bed_history WHERE hospital_id=? AND service=? ORDER BY date DESC LIMIT 28')
        .all(hospital, service));
  } finally { db.close(); }
}

/**
 * @param {string} path
 * @param {{hospital_id:string, service:string, horizon_days:number, additional_beds:number, extra_discharges_per_day:number}} input
 */
export function forecast(path, input) {
  const records = history(path, input.hospital_id, input.service);
  if (records.length !== 28) throw new Error('Se requieren 28 dias de historia.');
  const last = records[0];
  const staffed = last.staffed_beds + input.additional_beds;
  let census = last.occupied_beds;
  let baseline = census;
  const rows = [];
  const mean = (/** @type {typeof records} */ sample, /** @type {'admissions'|'discharges'} */ field) =>
    sample.reduce((sum, r) => sum + r[field], 0) / sample.length;
  for (let day = 1; day <= input.horizon_days; day++) {
    const date = addDays(last.date, day);
    const weekday = new Date(`${date}T00:00:00Z`).getUTCDay();
    const sample = records.filter(r => new Date(`${r.date}T00:00:00Z`).getUTCDay() === weekday);
    const admissions = Math.round(mean(sample, 'admissions') * 100) / 100;
    const baselineDischarges = Math.round(mean(sample, 'discharges') * 100) / 100;
    const discharges = Math.min(census + admissions, baselineDischarges + input.extra_discharges_per_day);
    census = Math.max(0, census + admissions - discharges);
    baseline = Math.max(0, baseline + admissions - baselineDischarges);
    const occupied = Math.round(census * 100) / 100;
    const pct = Math.round(occupied / staffed * 10000) / 100;
    const band = Math.ceil(1.96 * Math.sqrt(day) * Math.max(1, last.staffed_beds * 0.02));
    rows.push({
      date, expected_admissions: admissions, expected_discharges: Math.round(discharges * 100) / 100,
      expected_occupied_beds: occupied, staffed_beds: staffed, occupancy_pct: pct,
      baseline_occupied_beds: Math.round(baseline * 100) / 100,
      available_beds: Math.max(0, Math.floor(staffed - occupied)),
      overflow_beds: Math.max(0, Math.ceil(occupied - staffed)),
      illustrative_lower: Math.max(0, Math.floor(occupied - band)),
      illustrative_upper: Math.ceil(occupied + band),
      risk: pct >= 95 ? 'alto' : pct >= 85 ? 'medio' : 'bajo',
    });
  }
  return {
    model_id: 'bed-demand-demo', model_version: MODEL_VERSION, as_of: last.date,
    hospital_id: input.hospital_id, service: input.service, scenario: input,
    method: 'Media por dia de semana de los ultimos 28 dias para ingresos y salidas; balance diario de censo. No entrenado en SAS.',
    uncertainty: 'Banda ilustrativa +/- ceil(1.96 * sqrt(dia) * max(1, camas_base * 0.02)); NO intervalo de confianza calibrado.',
    rules: { version: 'bed-pressure-1.0.0', medium_at_pct: 85, high_at_pct: 95 },
    rows, notice: NOTICE,
  };
}

/** @param {ReturnType<typeof forecast>} result */
export function report(result) {
  const heading = `# Parte de camas - DEMO\n\n${NOTICE}\n\nHospital: ${result.hospital_id}; servicio: ${result.service}; cierre: ${result.as_of}.\nModelo: ${result.model_version}; regla: ${result.rules.version}.\n\n`;
  const table = '| Fecha | Camas ocupadas previstas | Camas operativas | Ocupacion % | Desbordamiento | Riesgo |\n|---|---:|---:|---:|---:|---|\n';
  return heading + table + result.rows.map(r =>
    `| ${r.date} | ${r.expected_occupied_beds} | ${r.staffed_beds} | ${r.occupancy_pct} | ${r.overflow_beds} | ${r.risk} |`).join('\n') +
    '\n\nPrevision sintetica, no validada clinicamente. Las altas adicionales son supuestos de planificacion, nunca instrucciones clinicas.\n';
}

export function envelope() {
  return { synthetic: true, backend: 'local-simulator-not-sas', as_of: SNAPSHOT_DATE, notice: NOTICE };
}
