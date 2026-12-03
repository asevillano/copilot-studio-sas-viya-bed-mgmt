# Formato de los documentos

Todos los documentos llevan en la cabecera o al principio **«DEMO – datos sintéticos»** y, al final, el
aviso: «Simulación con datos 100 % sintéticos de hospitales ficticios. No procede de SAS Viya real ni de
un modelo validado clínicamente. Apoyo a la planificación operativa, no a la decisión clínica.»

Nombre del fichero: `Parte-Camas-<HOSPITAL>-<servicio>-<AAAA-MM-DD>.docx` o
`Propuesta-Comite-<HOSPITAL>-<servicio>-<AAAA-MM-DD>.docx` (fecha de la reunión). Guárdalo en OneDrive y
da el enlace.

## Parte diario de camas (Word)
1. **Título:** «Parte diario de camas – DEMO». Subtítulo: hospital, servicio, fecha de la reunión.
2. **Datos de la previsión:** fecha de cierre (`as_of`), horizonte, `model_version`, `rules.version`.
3. **Situación al cierre:** camas ocupadas y operativas, ocupación y días seguidos por encima del 95 %
   (de `query_data`).
4. **Tabla por día** (escenario base): fecha, camas ocupadas previstas, camas operativas, % de
   ocupación, desbordamiento y riesgo. Resalta en rojo el riesgo alto y en ámbar el medio.
5. **Escenarios evaluados** (si los hay): una tabla por escenario o una tabla comparativa con la
   ocupación de cada día en cada escenario, y una frase de conclusión.
6. **Puntos clave:** de 3 a 5 viñetas.
7. **Aviso** de datos sintéticos.

## Propuesta al Comité de Contingencia (Word)
1. **Título:** «Propuesta al Comité de Contingencia – <servicio> <hospital> – DEMO».
2. **Conclusión** (3 líneas): situación, fase que corresponde y medida propuesta con su efecto previsto.
3. **Situación** [MCP]: ocupación de los últimos días y previsión base.
4. **Qué dice la normativa** [PGC-01, PCO-02]: nivel y fase, quién autoriza, condiciones y recursos
   teóricos del plan, con la sección.
5. **Recursos realmente disponibles** [correos, Teams, reuniones]: hoy y desde mañana, con la fuente de
   cada dato (persona, fecha y hora). Señala la diferencia con los recursos teóricos del plan.
6. **Escenarios** [MCP]: tabla comparativa del escenario base, el realista de hoy y, si cambia, el de los
   próximos días.
7. **Propuesta:** medidas, quién las autoriza y cuándo.
8. **Pendiente:** autorizaciones, validaciones clínicas (altas adicionales, demora de programados) y
   comunicaciones obligatorias con su plazo (por ejemplo, aviso a la Dirección General en 24 horas).
9. **Fuentes** y **aviso** de datos sintéticos.

## Excel (si se pide)
Hoja `Prevision` con las columnas de `export_report` en `csv` (`date`, `expected_occupied_beds`,
`staffed_beds`, `occupancy_pct`, `overflow_beds`, `risk`), una hoja por escenario y una hoja `Aviso` con
el aviso de datos sintéticos.
