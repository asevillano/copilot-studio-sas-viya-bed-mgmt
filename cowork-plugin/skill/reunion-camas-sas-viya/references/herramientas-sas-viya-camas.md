# Herramientas del conector SAS Viya Camas (simulado)

Simulan la forma de las herramientas del SAS Viya MCP Server con datos 100 % sintéticos. Todas son de
solo lectura. Cada respuesta lleva `synthetic: true`, `backend: local-simulator-not-sas`, `as_of`
(fecha de cierre) y `notice`.

## Identificadores
| Campo | Valores exactos |
|---|---|
| `hospital_id` | `HOSP-VAL` (Valencia), `HOSP-ALI` (Alicante), `HOSP-CAS` (Castellón) |
| `service` | `Medicina Interna`, `Cirugia General`, `Traumatologia`, `UCI` (sin tildes) |

## describe_demo
Sin parámetros. Devuelve hospitales, servicios, tablas y campos, el módulo de previsión, el informe y
las limitaciones. Llámala si no conoces algún identificador.

## query_data
SELECT de solo lectura en **SQLite** (no FedSQL), sin punto y coma ni comentarios. Máximo 200 filas por
página (`limit`, `start`). `target` es siempre `cas` (etiqueta de compatibilidad).

Tablas:
- `bed_history`: `date`, `hospital_id`, `service`, `staffed_beds`, `occupied_beds`, `admissions`,
  `discharges`, `occupancy_pct`. 90 días de cierres diarios; la última fecha es la fecha de cierre.
- `data_dictionary`: `column_name`, `definition`.

Consultas de ejemplo:
```sql
-- Últimos 7 cierres de un servicio
SELECT date, occupied_beds, staffed_beds, occupancy_pct FROM bed_history
WHERE hospital_id = 'HOSP-ALI' AND service = 'Medicina Interna' ORDER BY date DESC LIMIT 7

-- Media de las dos últimas semanas frente a las dos anteriores, por hospital
SELECT hospital_id,
  ROUND(AVG(CASE WHEN date >  date((SELECT MAX(date) FROM bed_history), '-14 day') THEN occupancy_pct END), 1) AS ult_14,
  ROUND(AVG(CASE WHEN date <= date((SELECT MAX(date) FROM bed_history), '-14 day')
                  AND date >  date((SELECT MAX(date) FROM bed_history), '-28 day') THEN occupancy_pct END), 1) AS ant_14
FROM bed_history WHERE service = 'Medicina Interna' GROUP BY hospital_id

-- Glosario
SELECT column_name, definition FROM data_dictionary
```

## score_data
Puntúa el módulo de previsión publicado. No entrena.
- `module_id`: `bed-demand-demo`; `step_id`: `score`.
- `input_data`: `hospital_id` y `service` (obligatorios), `horizon_days` (1-14, por defecto 7),
  `additional_beds` (0-50) y `extra_discharges_per_day` (0-10).

Respuesta: `model_version`, `as_of`, `scenario`, `method`, `uncertainty`,
`rules` (`version`, `medium_at_pct` = 85, `high_at_pct` = 95) y `rows`, una por día:

| Campo | Significado |
|---|---|
| `date` | Día de la previsión (empieza el día siguiente a `as_of`) |
| `expected_occupied_beds` | Camas ocupadas previstas en el escenario |
| `staffed_beds` | Camas operativas (incluye `additional_beds`) |
| `occupancy_pct` | Ocupación prevista; puede superar el 100 % |
| `baseline_occupied_beds` | Camas ocupadas previstas sin medidas |
| `available_beds` · `overflow_beds` | Camas libres · camas por encima de las operativas |
| `illustrative_lower` · `illustrative_upper` | Banda ilustrativa, **no** un intervalo de confianza |
| `expected_admissions` · `expected_discharges` | Ingresos y salidas previstos |
| `risk` | `bajo`, `medio` (≥ 85 %) o `alto` (≥ 95 %) |

## export_report
Parte de la reunión de camas. `report_id`: `bed-meeting-demo`; `export_format`: `summary` (Markdown) o
`csv`; mismos parámetros de escenario que `score_data` (`hospital_id`, `service`, `horizon_days`,
`additional_beds`, `extra_discharges_per_day`). Devuelve `filename`, `mime_type` y `content` dentro de la
respuesta (no un enlace). Con el SAS Viya real, exportaría un informe de Visual Analytics ya diseñado.
