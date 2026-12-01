# Contenido sintético de Microsoft 365 para la demo de gestión de camas

Correos, reuniones de Teams, chats y documentos de SharePoint **ficticios** que usa el Asistente de camas: los
documentos, como **conocimiento de SharePoint**, y los correos, reuniones y chats, con **Work IQ**. Los combina con la
previsión del MCP de SAS Viya simulado ([../hospital-bed-mcp](../hospital-bed-mcp/README.md)).

> Todo es sintético: hospital HOSP-ALI, personas, organismos (`*.example`) y cifras son ficticios.
> No es documentación real de ningún servicio de salud.

## La historia

Medicina Interna del HOSP-ALI lleva 5 días seguidos por encima del 95 % de ocupación (nivel rojo). Hoy (día **D**) la
supervisora de la Unidad de Gestión de Camas, **Laura Martí** (la cuenta con la que se hace la demo), tiene que preparar
el **Comité de Contingencia de las 13:00**, que decide si se activa la fase 2 del plan: abrir camas supletorias.

| Fuente | Qué aporta | Dónde |
|---|---|---|
| MCP (SAS Viya simulado) | Ocupación de cierre de los últimos días y previsión a 7 días con escenarios | `score_data`, `query_data` |
| Política PGC-01 | Niveles de alerta (85 % y 95 %), máximo de 10 ectópicos, prioridades, roles, aviso a la Dirección General en 24 h | SharePoint |
| Plan de contingencia PCO-02 | Fases: la fase 2 se activa con 3 días seguidos en rojo; la autorizan Dirección Médica y Dirección de Enfermería; 6 supletorias en la 5B; condiciones (personal y oxígeno) | SharePoint |
| Procedimiento PRC-03 | Orden del día de la reunión de camas y qué debe preparar la UGC | SharePoint |
| Recursos de contingencia (Excel) | Camas supletorias por planta, plazas de HaD, dotación mínima y hospitales de apoyo | SharePoint |
| Correo de la Jefa de Medicina Interna (D-1, 18:05) | 89 de 90 camas, 9 ectópicos, solicita activar el plan | Outlook |
| Correo de Urgencias (D-1, 19:40) | 11 pendientes de ingreso en Medicina Interna, 4 con más de 12 h | Outlook |
| Correo de la Directora de Enfermería (D-1, 20:15) | **Hoy solo puede dotar 4 de las 6 supletorias**; las 6, desde mañana | Outlook |
| Correo de HaD (D, 07:20) | Puede asumir **2 altas adicionales al día** | Outlook |
| Correo de Admisión (D, 07:45) | 14 ingresos programados, 5 demorables pendientes de validación clínica | Outlook |
| Circular de la Dirección General (D-6) | Comunicar la activación de la fase 2 en 24 h | Outlook |
| Chat «Gestión de camas – HOSP-ALI» | 9 ectópicos; **2 supletorias sin oxígeno hasta mañana por la tarde**; 9 pendientes en Urgencias; 5 altas previstas hoy | Teams |
| Reunión diaria de camas de D-1 (con chat) | Acuerdos: dotación, ingresos programados y llevar la decisión al Comité | Teams / Calendario |
| Reunión diaria de camas de D y Comité de Contingencia (D, 13:00) | Convocatorias de hoy | Calendario |

**El momento clave:** el plan dice 6 camas supletorias, pero los correos y Teams dicen que hoy solo hay 4 utilizables
(personal y oxígeno). El agente debe usar **4 camas y 2 altas más al día** como escenario en `score_data`, no las 6 del plan.

Coherencia con el MCP: el contenido cita la ocupación de cierre de D-2 (89/90) y D-1 (87/90). Para que coincida,
el MCP debe tener `DEMO_AS_OF` = D-1 (el comando `verificar` lo comprueba).

## Estructura

| Ruta | Contenido |
|---|---|
| [herramientas/sembrar_contenido.py](herramientas/sembrar_contenido.py) | Siembra el contenido en el tenant con Microsoft Graph |
| [herramientas/md2docx.js](herramientas/md2docx.js) | Conversión de Markdown a Word (requiere `npm install` en esta carpeta) |
| [seed/seed-config.json](seed/seed-config.json) | Sitio, correos, chats, reuniones y búsquedas de comprobación |
| [datos/fuentes/](datos/fuentes/) | Política, plan de contingencia y procedimiento en Markdown |
| [datos/generar_datos.py](datos/generar_datos.py) | Genera los Word y el Excel en `datos/salida/SharePoint/` |
| [datos/salida/SharePoint/](datos/salida/SharePoint/) | Documentos ya generados, listos para sembrar |
| [datos/correos.json](datos/correos.json) | Correos con fechas relativas (`"D-1 19:40"`) |
| [datos/teams/](datos/teams/) | Mensajes del chat de grupo y del chat de la reunión de D-1 |

Los datos de tu tenant (tenant, cuenta de la demo, compañeros y nombre del sitio) van en `config.local.json`, en la raíz
del repositorio. No se publica: copia `config.example.json` y rellénalo. El estado de cada siembra se guarda en
`seed/.estado-siembra.json`, que tampoco se publica.

### Qué hace el programa de siembra

- Paso **`sitio`**: crea un grupo privado de Microsoft 365 (y su sitio) con los compañeros como miembros.
- **Fechas relativas** al día de la demo (`--fecha-demo`): `D`, `D-1`, `D+1`… En el texto de correos, chats y reuniones,
  `{D-2}`, `{D-1}`… se sustituyen por la fecha (dd/mm), para que cada cifra lleve su fecha explícita («cierre de anoche
  (30/11)») y el agente no la confunda con la fecha del mensaje.
- **Varios compañeros** (`m365.companeros` en `config.local.json` o `--companeros`) en reuniones, chats y sitio.
- **Varios chats** y **mensajes en el chat de una reunión de Teams**.
- **Reuniones de Teams aunque Exchange no las genere:** si el calendario no tiene proveedores de reuniones en línea
  (habitual en tenants de demo), `isOnlineMeeting` no crea el enlace de Teams. El programa crea la reunión con la API de
  reuniones en línea y añade el enlace al evento del calendario; así existe su chat.
- Las reuniones se identifican por asunto y fecha (puede haber dos «Reunión diaria de camas»).
- `verificar` comprueba que la fecha de cierre del MCP es D-1, si cada reunión tiene Teams y si la búsqueda de
  Microsoft 365 ya indexa documentos, correos, chats y reuniones.
- Inicia sesión con el cliente público *Microsoft Graph Command Line Tools* y guarda la caché en
  `%LOCALAPPDATA%\camas-mcp-demo`. Permisos delegados: `Sites.ReadWrite.All`, `Mail.ReadWrite`, `Calendars.ReadWrite`,
  `Chat.ReadWrite`, `ChatMessage.Send`, `ChannelMessage.Read.All` (búsqueda de mensajes de chat), `Group.ReadWrite.All`
  (crear el sitio) y `OnlineMeetings.ReadWrite` (reuniones de Teams y su chat).

## Personas

| Persona (ficticia) | Papel | Cómo aparece |
|---|---|---|
| Laura Martí | Supervisora de la Unidad de Gestión de Camas | Es la cuenta de la demo (en Teams se ve con el nombre de esa cuenta) |
| Dra. Marta Ferrer | Jefa de Servicio de Medicina Interna | Correo y chat de la reunión |
| Dr. Andrés Soler | Coordinador de Urgencias | Correo y chat |
| Pilar Navarro | Directora de Enfermería | Correo |
| Jordi Pastor | Jefe de Admisión | Correos y chats |
| Dra. Elena Climent | Jefa de Hospitalización a Domicilio | Correo |
| Rosa Gil | Supervisora de la planta 5 de Medicina Interna | Chat |
| Dos compañeros | Usuarios reales del tenant (`config.local.json`) | Miembros del sitio, asistentes de las reuniones y miembros de los chats |

Los mensajes de Teams los publica la cuenta de la demo con el autor simulado en el texto:
`[Simulado – Rosa Gil (…) · 25/11/2026 21:30]`.

## Sembrar para una fecha de demo

Desde la carpeta `contenido-m365`:

```powershell
npm install --prefix herramientas                              # solo si se regeneran los Word
python datos\generar_datos.py                                  # solo si cambian los .md o el Excel
python herramientas\sembrar_contenido.py . limpiar             # si ya había contenido para otra fecha
python herramientas\sembrar_contenido.py . todo --fecha-demo 2026-12-01
az containerapp update -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --set-env-vars DEMO_AS_OF=2026-11-30
python herramientas\sembrar_contenido.py . verificar           # MCP de camas = OK y búsquedas = indexado
```

- La primera vez se abre el navegador para iniciar sesión y aceptar los permisos.
- **Indexación:** la búsqueda de Microsoft 365 puede tardar desde minutos hasta unas horas en encontrar los elementos
  nuevos; `verificar` muestra «pendiente» hasta entonces. Siembra el día antes.
- Conviene que D sea de martes a viernes: el contenido tiene correos y chats de la víspera.
- `limpiar` borra correos, reuniones y mensajes de la fecha sembrada; el sitio y sus documentos se mantienen.

## Configurar el agente

Los documentos de SharePoint se añaden como **Conocimiento** (URL de la carpeta `Gestion-de-Camas-HOSP-ALI`, sin
«Buscar en todos los sitios web») y **Work IQ** se queda solo con **Outlook mail**, **Calendar** y **Teams**. Con
SharePoint en Work IQ, el agente descargaba los documentos y no conseguía extraer su texto. El detalle, la descripción
del conocimiento, las instrucciones del agente y el acto de demo están en
[../hospital-bed-mcp/README.md](../hospital-bed-mcp/README.md).
