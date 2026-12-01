import { DatabaseSync } from 'node:sqlite';

export const HOSPITALS = ['HOSP-VAL', 'HOSP-ALI', 'HOSP-CAS'];
export const SERVICES = ['Medicina Interna', 'Cirugia General', 'Traumatologia', 'UCI'];
export const MODEL_VERSION = 'synthetic-weekday-trend-1.0.0';
export const NOTICE = 'DEMO: datos 100 % sinteticos. No ejecuta SAS Viya. No es un modelo clinico validado. Apoyo operativo sujeto a revision humana.';
export const SNAPSHOT_DATE = process.env.DEMO_AS_OF ?? new Date().toISOString().slice(0, 10);
if (!/^\d{4}-\d{2}-\d{2}$/.test(SNAPSHOT_DATE) ||
    new Date(`${SNAPSHOT_DATE}T00:00:00Z`).toISOString().slice(0, 10) !== SNAPSHOT_DATE) {
  throw new Error('DEMO_AS_OF debe ser una fecha ISO valida.');
}

/** @param {string} day @param {number} offset */
export function addDays(day, offset) {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

/** @param {number} seed */
function randomGenerator(seed) {
  return () => {
    seed = (1664525 * seed + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

/** @param {string} path @param {string} [asOf] */
export function createDatabase(path, asOf = SNAPSHOT_DATE) {
  const db = new DatabaseSync(path);
  try {
    db.exec(`
      CREATE TABLE bed_history (
        date TEXT NOT NULL, hospital_id TEXT NOT NULL, service TEXT NOT NULL,
        staffed_beds INTEGER NOT NULL, occupied_beds INTEGER NOT NULL,
        admissions INTEGER NOT NULL, discharges INTEGER NOT NULL,
        occupancy_pct REAL NOT NULL,
        PRIMARY KEY(date, hospital_id, service)
      );
      CREATE TABLE data_dictionary (column_name TEXT PRIMARY KEY, definition TEXT NOT NULL);
    `);
    const insert = db.prepare('INSERT INTO bed_history VALUES (?, ?, ?, ?, ?, ?, ?, ?)');
    const rand = randomGenerator(20261119);
    for (const [hi, hospital] of HOSPITALS.entries()) {
      for (const [si, service] of SERVICES.entries()) {
        const capacity = [100, 65, 75, 20][si] - hi * [10, 5, 5, 2][si];
        let occupied = Math.round(capacity * (si === 0 ? 0.88 : 0.78));
        for (let day = -89; day <= 0; day++) {
          const date = addDays(asOf, day);
          const weekday = new Date(`${date}T00:00:00Z`).getUTCDay();
          const weekend = weekday === 0 || weekday === 6;
          const admissions = Math.max(1, Math.round(capacity * (weekend ? 0.08 : 0.12) + rand() * 4 - 2));
          // A gentle late-period surge makes the bed meeting scenario reproducible.
          const target = capacity * ((si === 0 ? 0.89 : 0.79) + (day > -14 ? 0.055 : 0));
          const discharges = Math.max(0, Math.min(occupied + admissions,
            Math.round(admissions + (occupied - target) * 0.3 + rand() * 4 - 2)));
          occupied += admissions - discharges;
          insert.run(date, hospital, service, capacity, occupied, admissions, discharges,
            Math.round(occupied / capacity * 10000) / 100);
        }
      }
    }
    const dictionary = {
      date: 'Fecha UTC del cierre diario; la ultima fecha es la instantanea de la demo.',
      hospital_id: 'Hospital ficticio: HOSP-VAL, HOSP-ALI o HOSP-CAS. No representan centros reales.',
      service: 'Servicio sintetico: Medicina Interna, Cirugia General, Traumatologia o UCI.',
      staffed_beds: 'Camas operativas con dotacion. Denominador de ocupacion; no camas fisicas totales.',
      occupied_beds: 'Censo al cierre; puede superar camas operativas y representa desbordamiento simulado.',
      admissions: 'Ingresos agregados del dia, sin registros individuales de pacientes.',
      discharges: 'Salidas agregadas del dia. Censo(t)=censo(t-1)+ingresos(t)-salidas(t).',
      occupancy_pct: '100 * occupied_beds / staffed_beds; no se limita al 100 %.',
    };
    const statement = db.prepare('INSERT INTO data_dictionary VALUES (?, ?)');
    for (const [column, definition] of Object.entries(dictionary)) statement.run(column, definition);
  } finally {
    db.close();
  }
}
