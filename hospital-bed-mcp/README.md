# Demo: gestión de camas con Copilot Studio y el MCP de SAS Viya (simulado)

1. [Introducción](#1-introducción)
2. [Arquitectura y seguridad](#2-arquitectura-y-seguridad)
3. [Prerrequisitos](#3-prerrequisitos)
4. [Despliegue desde cero](#4-despliegue-desde-cero)
   - [Base común: MCP y contenido de Microsoft 365 (pasos 1 a 5)](#paso-1-probar-el-código-en-local-opcional)
   - [A. Agente de Copilot Studio con el harness de Microsoft Copilot (nuevo harness; pasos 6 a 9)](#paso-6-crear-el-entorno-y-el-agente-en-copilot-studio)
   - [B. Agente de Copilot Studio con el harness estándar](#alternativa-agente-con-el-harness-estándar)
   - [C. Agente declarativo de Microsoft 365 Copilot con Agents Toolkit](#alternativa-agente-declarativo-de-microsoft-365-copilot-con-agents-toolkit)
   - [D. Plugin de Copilot Cowork](#alternativa-plugin-de-copilot-cowork)
   - [Mantenimiento](#mantenimiento)
5. [Guion de la demo](#5-guion-de-la-demo)
6. [Solución de problemas](#6-solución-de-problemas)
7. [Exportación e importación de datos](#7-exportación-e-importación-de-datos)
8. [Conectar con un SAS Viya MCP Server real](#8-conectar-con-un-sas-viya-mcp-server-real)

## 1. Introducción

Demo para un servicio de salud autonómico del **caso de uso 1 de SAS Viya en sanidad: previsión de
demanda y gestión de camas**. Un agente de **Copilot Studio**, el *Asistente de camas*, ayuda a la Unidad de Gestión de
Camas a preparar la reunión diaria de camas y el Comité de Contingencia. Combina tres fuentes:

- **Analítica de SAS Viya por MCP:** histórico de camas, previsión de ocupación a 7 días con escenarios y parte diario.
  Como no hay un SAS Viya disponible, un **servidor MCP propio en Azure Container Apps** imita la forma de las
  herramientas del [SAS Viya MCP Server](https://github.com/sassoftware/sas-mcp-server) (`query_data`, `score_data`,
  `export_report`) con datos sintéticos.
- **Normativa del hospital:** política de gestión de camas, plan de contingencia, procedimiento de la reunión diaria y
  recursos de contingencia en **SharePoint**, añadidos al agente como conocimiento.
- **Contexto del día a día con Work IQ:** correos y convocatorias de **Outlook**, y reuniones y chats de **Teams**.

La historia de la demo: Medicina Interna del hospital ficticio HOSP-ALI lleva 5 días por encima del 95 % de ocupación.
El plan de contingencia prevé 6 camas supletorias, pero los correos y Teams dicen que hoy solo hay 4 utilizables (por
personal y oxígeno). El agente lo descubre, simula ese escenario en «SAS» y prepara la propuesta para el Comité.

> **Todo es sintético y no es SAS.** Hospitales HOSP-VAL, HOSP-ALI y HOSP-CAS ficticios; 4 servicios y 90 días de
> histórico; personas, correos, chats y documentos inventados. La previsión es un modelo simple y explicable, no un
> modelo de SAS ni validado clínicamente. Cada respuesta del MCP lo indica (`synthetic: true`,
> `backend: local-simulator-not-sas`).

### Qué cambia con el SAS Viya MCP Server real (expectativa del cliente)

**Referencia:** [sassoftware/sas-mcp-server](https://github.com/sassoftware/sas-mcp-server)
(`https://github.com/sassoftware/sas-mcp-server`), el servidor MCP oficial de SAS para SAS Viya. Esta demo imita la
forma de sus herramientas según la rama `main` consultada en noviembre de 2026. Ficheros consultados:

| Fichero del repositorio de SAS | Para qué se usó |
|---|---|
| [README.md](https://github.com/sassoftware/sas-mcp-server/blob/main/README.md) | Herramientas, bloques, modo de solo lectura y despliegue |
| [examples/copilot-studio/README.md](https://github.com/sassoftware/sas-mcp-server/blob/main/examples/copilot-studio/README.md) | Integración con Copilot Studio: OAuth con *Dynamic discovery*, caché de herramientas por conexión y el problema del prefijo `catalog_` (MCS-2011) |
| [examples/microsoft-copilot.md](https://github.com/sassoftware/sas-mcp-server/blob/main/examples/microsoft-copilot.md) | Comparativa entre Copilot Studio y Microsoft 365 Copilot |
| [src/sas_mcp_server/tools/compute.py](https://github.com/sassoftware/sas-mcp-server/blob/main/src/sas_mcp_server/tools/compute.py) | Contrato de `query_data` (FedSQL sobre CAS o compute) |
| [src/sas_mcp_server/tools/model_scoring.py](https://github.com/sassoftware/sas-mcp-server/blob/main/src/sas_mcp_server/tools/model_scoring.py) | Contrato de `score_data` (`module_id`, `step_id`, `input_data` sobre un módulo MAS publicado) |
| [src/sas_mcp_server/tools/reports.py](https://github.com/sassoftware/sas-mcp-server/blob/main/src/sas_mcp_server/tools/reports.py) | Contrato de `export_report` (formatos de exportación de Visual Analytics) |

| Aspecto | SAS Viya MCP Server | Esta demo |
|---|---|---|
| `score_data` | Puntúa un módulo de SAS Micro Analytic Service **ya publicado**; no entrena. El cliente necesita construir y publicar el modelo de previsión (por ejemplo, con AutoML o Model Studio) | Función de previsión en el código (`bed-demand-demo`) |
| `export_report` | Exporta un informe de **Visual Analytics ya diseñado** (PDF, PNG, Excel…) | Genera el parte en el momento (Markdown o CSV); el agente lo convierte en Word |
| `query_data` | FedSQL sobre tablas CAS | SQLite: las consultas que genera el agente pueden variar |
| Identidad | Cada llamada con los permisos de SAS Viya del usuario (SAS Logon) | Entra ID con el rol `Camas.Lector`; sin permisos por hospital ni por fila |
| Autenticación en Copilot Studio | OAuth 2.0 → *Dynamic discovery* (registro dinámico de clientes) | OAuth 2.0 → *Manual*, porque Entra ID no admite el registro dinámico |
| Herramientas | 115-137, en bloques que se activan por separado | 4 |
| Vistas interactivas | Solo en Microsoft 365 Copilot; en Copilot Studio llegan como texto | Texto |
| Red | El servidor necesita una URL HTTPS pública (punto delicado si SAS Viya está en los servidores del hospital) | ACA con ingreso público |

## 2. Arquitectura y seguridad

```mermaid
flowchart LR
  U["Supervisora de camas<br/>(Teams o web)"] --> A

  subgraph CS["Copilot Studio · entorno de Power Platform"]
    A["Asistente de camas<br/>harness Microsoft Copilot<br/>orquestación generativa"]
    K["Conocimiento<br/>SharePoint"]
    W["Work IQ<br/>Outlook mail · Calendar · Teams"]
    C["Herramienta MCP<br/>SAS Viya Camas demo<br/>OAuth 2.0 manual"]
    A --> K
    A --> W
    A --> C
  end

  subgraph M365["Microsoft 365 (contenido sintético)"]
    SP["Sitio Gestión de Camas (demo)<br/>PGC-01 · PCO-02 · PRC-03 · recursos"]
    OL["Buzón y calendario<br/>correos · reuniones · Comité"]
    TM["Teams<br/>chat de camas · chat de la reunión"]
  end
  K --> SP
  W --> OL
  W --> TM

  subgraph ENTRA["Microsoft Entra ID"]
    APPC["App cliente<br/>Camas MCP Demo - Copilot Studio"]
    APPA["App API<br/>ámbito Beds.Read · rol Camas.Lector"]
  end
  C -. "token delegado del usuario" .-> APPC
  APPC -. "consentimiento de administrador" .-> APPA

  subgraph AZ["Azure · grupo de recursos · Spain Central"]
    ACA["Container App<br/>ca-mcp-camas-sas-demo<br/>Node 24 · MCP Streamable HTTP"]
    DB[("SQLite temporal en el contenedor<br/>bed_history · data_dictionary")]
    ACR["Container Registry"]
    LA["Log Analytics<br/>auditoría de llamadas"]
    ACA --> DB
    ACR -- "imagen (AcrPull con identidad gestionada)" --> ACA
    ACA --> LA
  end
  C -- "HTTPS POST /mcp + Bearer" --> ACA
```

Flujo de autenticación de una llamada al MCP:

```mermaid
sequenceDiagram
  participant U as Usuario
  participant CS as Copilot Studio
  participant E as Entra ID
  participant M as MCP en ACA
  U->>CS: Pregunta
  CS->>E: Inicio de sesión del usuario (primera vez, OAuth 2.0)
  E-->>CS: Token v2 (aud = app API, scp = Beds.Read, roles = Camas.Lector)
  CS->>M: POST /mcp con Authorization: Bearer
  M->>E: Claves públicas (JWKS) del tenant
  M->>M: Valida firma, emisor, audiencia, tenant, ámbito y rol
  M-->>CS: Resultado de la herramienta (con aviso de datos sintéticos)
  M->>M: Registra usuario, herramienta y modelo en el log
```

### Componentes

| Componente | Detalle |
|---|---|
| Agente *Asistente de camas* | Copilot Studio, harness de Microsoft Copilot (razona en varios pasos, entorno de ejecución propio y crea Word, Excel y PDF). Instrucciones en el [paso 4.8](#paso-8-configurar-el-agente). Alternativa con el [harness estándar](#alternativa-agente-con-el-harness-estándar) |
| Servidor MCP | Node 24 con el SDK de MCP; transporte Streamable HTTP sin estado (`POST /mcp`, respuestas JSON). Una réplica de 0,5 vCPU y 1 GiB. `GET /healthz` devuelve el estado y la fecha de cierre |
| Datos del MCP | SQLite generado al arrancar con una semilla fija: `bed_history` (1.080 filas: 3 hospitales × 4 servicios × 90 días) y `data_dictionary` (8 columnas). Se borra al parar el contenedor. Ver el [apartado 7](#7-exportación-e-importación-de-datos) |
| Fecha de cierre (`as_of`) | Último día del histórico. Se fija con `DEMO_AS_OF` (para la demo, el día anterior a la demo); si no se fija, es el día de arranque del contenedor |
| Modelo de previsión | `synthetic-weekday-trend-1.0.0`: media por día de la semana de los últimos 28 días para ingresos y altas, y balance diario del censo. Regla de riesgo `bed-pressure-1.0.0`: medio desde el 85 % y alto desde el 95 % |
| Conocimiento de SharePoint | Carpeta `Gestion-de-Camas-HOSP-ALI` del sitio *Gestión de Camas (demo)* (grupo privado de Microsoft 365) |
| Work IQ | Solo Outlook mail, Calendar y Teams. SharePoint llega por el conocimiento: con Work IQ, el agente descargaba los documentos y no conseguía extraer su texto |
| Contenido de Microsoft 365 | 4 documentos, 7 correos, 3 reuniones de Teams y 2 chats sintéticos, fechados respecto al día de la demo. Se crean con [../contenido-m365](../contenido-m365/README.md) |

Herramientas del MCP (todas de solo lectura, `readOnlyHint`):

| Herramienta | Equivalente en SAS | Qué hace en la demo |
|---|---|---|
| `describe_demo` | Descubrimiento (`list_castables`, `get_castable_columns`…) | Hospitales, servicios, tablas, módulo, informe y limitaciones |
| `query_data` | `query_data` (FedSQL sobre CAS) | Un SELECT de solo lectura (SQLite) sobre `bed_history` o `data_dictionary` |
| `score_data` | `score_data` (módulo MAS publicado) | Previsión de 1 a 14 días con escenarios (`additional_beds`, `extra_discharges_per_day`) y nivel de riesgo |
| `export_report` | `export_report` (informe de Visual Analytics) | Parte diario de camas en Markdown o CSV, devuelto como texto |

Ninguna empieza por `catalog_`: ese prefijo rompe Copilot Studio con el error MCS-2011.

### Código

| Ruta | Contenido |
|---|---|
| `src/server.js` | Arranque: configuración, base de datos y servidor HTTP |
| `src/app.js` | Express, autenticación de cada petición, metadatos OAuth y las 4 herramientas MCP |
| `src/auth.js` | Validación de los tokens de Entra ID |
| `src/data.js` | Generación de los datos sintéticos y diccionario de datos |
| `src/analytics.js` · `src/query-worker.js` | `query_data` en un proceso aparte, previsión y parte |
| `test/server.test.js` | Pruebas de extremo a extremo con un cliente MCP real y tokens firmados en local |
| `scripts/deploy.ps1` | Despliegue idempotente: Entra ID, ACR, compilación de la imagen y Container App |
| `scripts/add-redirect-uri.ps1` | Registra la URL de retorno de Copilot Studio en la app cliente |
| `scripts/expected-values.mjs` | Cifras esperadas del guion para la fecha de cierre del servidor |
| `../config.example.json` | Plantilla de `config.local.json`, con los datos de tu tenant (no se publica) |
| `scripts/export-data.mjs` · `scripts/export-xlsx.py` | Exportación de los datos a CSV y Excel |
| `deployment.json` | Resultado del despliegue: URL del MCP, IDs de las apps y recursos (sin secretos) |
| [../contenido-m365](../contenido-m365/README.md) | Documentos, correos, chats, reuniones y el programa que los siembra en el tenant |

### Seguridad

- **Sin acceso anónimo:** sin token, el MCP responde 401 con `WWW-Authenticate` y los metadatos de recurso protegido
  (RFC 9728). No existe un modo sin autenticación.
- **Validación del token en cada llamada:** firma con las claves del tenant, emisor, audiencia (la app API), tenant,
  versión 2.0, ámbito delegado `Beds.Read` y rol `Camas.Lector`. Sin ámbito o sin rol, 403.
- **Solo usuarios asignados:** la app cliente exige asignación (`appRoleAssignmentRequired`). Quien no está asignado no
  puede iniciar sesión (`AADSTS50105`). El consentimiento de administrador está concedido, así que nadie ve avisos de
  consentimiento.
- **Secreto del cliente:** solo lo usa Copilot Studio. Se guarda fuera del proyecto, en
  `%USERPROFILE%\.hospital-bed-mcp\copilot-studio-oauth.json`, con permisos solo para el usuario que despliega, y
  caduca a los 90 días (la fecha está en `secret_expires` del mismo fichero).
- **Solo lectura:** `query_data` admite una sola sentencia `SELECT` o `WITH`, sin comentarios ni punto y coma, con la base
  abierta en solo lectura y sin extensiones. Cada consulta corre en un proceso aparte que se termina a los 2 s; como máximo
  4 consultas simultáneas y 200 filas por página.
- **Auditoría:** cada llamada queda en Log Analytics con el usuario (`oid` de Entra), la herramienta, el `request_id`, la
  versión del modelo y la duración. No se registran los datos devueltos.
- **Imagen:** se compila en ACR y la Container App la descarga con su identidad gestionada (rol AcrPull); el registro no
  tiene usuario administrador.
- **Microsoft 365:** el conocimiento de SharePoint y Work IQ usan los permisos de Microsoft 365 del usuario. El agente no
  envía correos, no crea reuniones y no publica en Teams sin confirmación explícita.
- **Datos:** no hay datos de pacientes, solo agregados diarios por servicio. MCP y datos en Spain Central. Crea el
  entorno de Power Platform en la región Europa.
- **Normativa:** con el cliente habría que trasladarlo a RGPD, LOPDGDD y ENS. El agente es apoyo a la planificación, no a
  la decisión clínica.

## 3. Prerrequisitos

**Herramientas en el equipo**

| Herramienta | Para qué |
|---|---|
| PowerShell 7 | Scripts de despliegue |
| Azure CLI con la extensión `containerapp` (`az extension add -n containerapp`) | Recursos de Azure y llamadas a Microsoft Graph |
| Node.js 24 o superior | Pruebas locales y scripts `.mjs` (usa el SQLite integrado de Node) |
| Python 3 con `msal`, `requests`, `python-docx` y `openpyxl` | Programa de siembra del contenido de Microsoft 365 y exportación a Excel |
| `npm install` en `contenido-m365/herramientas` (paquete `docx`) | Conversión de los documentos Markdown a Word (solo si se regeneran; los Word ya están en el repositorio) |

No hace falta Docker: la imagen se compila en Azure Container Registry.

**Azure**

- Suscripción con los proveedores `Microsoft.App`, `Microsoft.ContainerRegistry` y `Microsoft.OperationalInsights` registrados.
- Rol **Propietario** en la suscripción o en el grupo de recursos, porque el despliegue asigna el rol AcrPull a la
  identidad de la Container App. Con **Colaborador**, alguien con permisos tiene que asignar ese rol.

**Microsoft Entra ID**

- Permiso para crear registros de aplicación, conceder el consentimiento de administrador y asignar usuarios a
  aplicaciones: por ejemplo, el rol **Administrador de aplicaciones en la nube**, o el de administrador global.
- Para crear el sitio de SharePoint con el programa de siembra: poder crear grupos de Microsoft 365.

**Microsoft 365 y Copilot Studio**

- Entorno de Power Platform **con Dataverse** (recomendado en la región Europa), con rol de creador o de administrador
  del sistema.
- Licencia de Copilot Studio (o facturación por consumo) y acceso al **harness de Microsoft Copilot** (o al harness
  estándar, con la [alternativa](#alternativa-agente-con-el-harness-estándar) del paso 4).
- Para el **agente declarativo** de Microsoft 365 Copilot ([alternativa](#alternativa-agente-declarativo-de-microsoft-365-copilot-con-agents-toolkit)):
  VS Code con Microsoft 365 Agents Toolkit 6.12.0 o superior, licencia de Microsoft 365 Copilot y carga de apps
  personalizadas permitida en Teams. No necesita Copilot Studio.
- Para el **plugin de Copilot Cowork** ([alternativa](#alternativa-plugin-de-copilot-cowork)): licencia de Microsoft 365
  Copilot, facturación por uso (Copilot Credits) con directiva de gasto y Python con `pyyaml`, `pillow` y `jsonschema`.
- **Work IQ**: usuarios con licencia de Microsoft 365 Copilot, o facturación por consumo habilitada.
- Usuarios de la demo con buzón y Teams. El contenido se siembra en el buzón de la cuenta con la que se hace la demo, y
  hacen falta dos compañeros del tenant para las reuniones y los chats.
- Directivas de datos (DLP) que permitan conectores MCP personalizados en el entorno.

**Configuración local (no se publica)**

Los datos de tu tenant no van en el repositorio. Copia `config.example.json` (en la raíz) como `config.local.json` y
rellénalo; `.gitignore` lo excluye:

| Sección | Campos | Lo usa |
|---|---|---|
| `azure` | `subscriptionId`, `resourceGroup`, `location`, `environmentName`, `appName`, `apiAppDisplayName`, `clientAppDisplayName`, `acrPrefix`, `readerUserPrincipalNames` | `scripts/deploy.ps1` (los parámetros explícitos prevalecen) |
| `m365` | `tenantId`, `demoAccount`, `companeros` (UPN de dos usuarios del tenant), `sitio.nombre`, `sitio.alias` | `contenido-m365/herramientas/sembrar_contenido.py` |

Para tus propias notas del despliegue (URL del MCP, IDs de las apps, entorno de Power Platform, URL de retorno
registrada…), usa un `DESPLIEGUE-LOCAL.md` en la raíz: también está excluido. Los comandos de este README usan los
nombres por defecto (`rg-camas-mcp-demo`, `ca-mcp-camas-sas-demo`…); sustitúyelos por los tuyos si los cambias.

## 4. Despliegue desde cero

Los comandos se ejecutan desde la carpeta `hospital-bed-mcp`, salvo que se indique otra.

Los pasos 1 a 5 (MCP y contenido de Microsoft 365) son comunes. Después, elige cómo se usa el asistente:

| Aproximación | Dónde se usa | Correo, calendario y Teams | Parte para la reunión | Apartado |
|---|---|---|---|---|
| **A.** Copilot Studio, harness de Microsoft Copilot (nuevo) | Copilot Studio, Teams y Microsoft 365 Copilot | Work IQ | Word o PDF | [Pasos 6 a 9](#paso-6-crear-el-entorno-y-el-agente-en-copilot-studio) |
| **B.** Copilot Studio, harness estándar | Copilot Studio, Teams y Microsoft 365 Copilot | Servidores MCP de Microsoft 365 (Agent 365) | Tabla o CSV | [Alternativa B](#alternativa-agente-con-el-harness-estándar) |
| **C.** Agente declarativo con Agents Toolkit | Microsoft 365 Copilot, en **Agentes** | Capacidades del agente | Tabla o CSV | [Alternativa C](#alternativa-agente-declarativo-de-microsoft-365-copilot-con-agents-toolkit) |
| **D.** Plugin de Copilot Cowork | Microsoft 365 Copilot, modo **Cowork** | Los datos de Microsoft 365 del usuario | Word o Excel | [Alternativa D](#alternativa-plugin-de-copilot-cowork) |

El MCP, el contenido sintético y el guion de la demo son los mismos en las cuatro. El creador de agentes de Microsoft 365
Copilot (Agent Builder) no admite herramientas MCP, por eso no es una opción.

### Paso 1. Probar el código en local (opcional)

```powershell
npm install
npm run check   # comprobación de tipos
npm test        # 7 pruebas: autenticación (401/403), herramientas, SQL bloqueado y escenarios
```

### Paso 2. Iniciar sesión en Azure

```powershell
az login --tenant <tenant-id>
az account set --subscription <suscripción>
az provider register -n Microsoft.App; az provider register -n Microsoft.ContainerRegistry; az provider register -n Microsoft.OperationalInsights
```

### Paso 3. Desplegar el MCP y las apps de Entra ID

```powershell
Copy-Item ..\config.example.json ..\config.local.json   # y rellénalo (ver «Configuración local»)
./scripts/deploy.ps1
```

Sin `config.local.json`, usa la suscripción activa de Azure CLI y los nombres por defecto; cualquier valor se puede
pasar también como parámetro (`-SubscriptionId`, `-ResourceGroup`, `-Location`, `-AppName`…).

El script es idempotente: si algo ya existe, lo reutiliza. Hace lo siguiente:

1. **App API** *Camas MCP Demo API*: tokens v2, ámbito delegado `Beds.Read` y rol de aplicación `Camas.Lector`.
2. **App cliente** *Camas MCP Demo - Copilot Studio*: permisos `Beds.Read`, `openid` y `offline_access` con
   consentimiento de administrador, asignación de usuarios obligatoria y un **secreto de 90 días**.
3. **Usuarios:** asigna el rol `Camas.Lector` y el acceso a la app cliente a quien despliega. Para añadir más:
   `-ReaderUserPrincipalNames 'ana@contoso.com','luis@contoso.com'`.
4. **Azure:** grupo de recursos, ACR Basic sin usuario administrador, compilación de la imagen en ACR, entorno de
   Container Apps (crea su Log Analytics) y Container App con una réplica, ingreso HTTPS público e identidad gestionada.
5. **Resultados:**
   - `deployment.json`: URL del MCP, IDs de las apps y recursos.
   - `%USERPROFILE%\.hospital-bed-mcp\copilot-studio-oauth.json`: valores OAuth para Copilot Studio, **con el secreto**.

Para volver a desplegar tras cambiar el código, ejecuta de nuevo el mismo comando: compila una imagen nueva y actualiza
la Container App.

### Paso 4. Fijar la fecha de cierre y comprobar el MCP

La fecha de cierre debe ser el **día anterior a la demo** (D-1), para que coincida con lo que citan los correos y chats:

```powershell
az containerapp update -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --set-env-vars DEMO_AS_OF=<D-1>
$url = (Get-Content deployment.json -Raw | ConvertFrom-Json).mcp_url
Invoke-RestMethod ($url -replace '/mcp$', '/healthz')                         # status: ok, as_of: <D-1>
(Invoke-WebRequest $url -Method Post -SkipHttpErrorCheck).StatusCode          # 401: exige token
```

### Paso 5. Sembrar el contenido de Microsoft 365

Detalle en [../contenido-m365/README.md](../contenido-m365/README.md). La primera vez se abre el navegador para iniciar
sesión con la cuenta de la demo y aceptar los permisos.

```powershell
cd ..\contenido-m365
python datos\generar_datos.py                                      # solo si cambian los documentos
python herramientas\sembrar_contenido.py . todo --fecha-demo <D>
python herramientas\sembrar_contenido.py . verificar            # MCP de camas = OK y los 4 índices = indexado
cd ..\hospital-bed-mcp
```

El paso `todo` crea el sitio *Gestión de Camas (demo)* con los compañeros de `config.local.json` como miembros, sube los 4 documentos y
crea los correos, las 3 reuniones de Teams (con mensajes en el chat de la de la víspera) y el chat de gestión de camas.
La indexación puede tardar horas: siémbralo la víspera.

### Paso 6. Crear el entorno y el agente en Copilot Studio

1. En el [centro de administración de Power Platform](https://admin.powerplatform.microsoft.com/environments), crea un
   entorno con **Dataverse**, preferiblemente en la región **Europa**, y comprueba que las directivas de datos permiten
   conectores MCP personalizados.
2. En [Copilot Studio](https://copilotstudio.microsoft.com), selecciona el entorno y crea un agente con el **harness de
   Microsoft Copilot**:
   - **Nombre:** *Asistente de camas*.
   - **Orquestación generativa:** activada (necesaria para MCP).

### Paso 7. Conectar el MCP al agente

1. **Herramientas → + Añadir herramienta → Model Context Protocol** y rellena con `deployment.json` y
   `copilot-studio-oauth.json`:

   | Campo | Valor |
   |---|---|
   | Nombre del servidor | `SAS Viya Camas demo` (debe estar libre en el entorno) |
   | Descripción | Simulación del MCP de SAS Viya con datos sintéticos de camas hospitalarias: consulta histórica, previsión de ocupación y parte diario. |
   | URL del servidor | `mcp_url` de `deployment.json` |
   | Autenticación | **OAuth 2.0 → Manual** |
   | Client ID · Client secret | `client_id` · `client_secret` |
   | Authorization URL · Token URL template · Refresh URL | `authorization_url` · `token_url` · `refresh_url` |
   | Scopes | `scopes` (`api://<id-app-API>/Beds.Read offline_access`) |

2. Pulsa **Crear** y copia la **URL de retorno** (*callback URL*) que aparece. Regístrala en la app cliente **antes** de
   crear la conexión; si no, el inicio de sesión falla con `AADSTS50011`:

   ```powershell
   ./scripts/add-redirect-uri.ps1 -RedirectUri 'https://global.consent.azure-apim.net/redirect/...'
   ```

   El script la añade a las URI de redirección web de la app cliente sin borrar las existentes. Cada servidor MCP que se
   crea tiene su propia URL de retorno: si creas otro (en otro entorno, en otro agente o para refrescar la lista de
   herramientas), registra también la nueva. Conviene anotar las registradas en tu `DESPLIEGUE-LOCAL.md`.

3. **Siguiente → Crear nueva conexión → Crear**, inicia sesión con un usuario asignado y pulsa **Añadir al agente**.
4. En **Herramientas** deben aparecer `describe_demo`, `query_data`, `score_data` y `export_report`.

Copilot Studio guarda la lista de herramientas por conexión: si cambian las herramientas del MCP, crea un servidor MCP nuevo.

### Paso 8. Configurar el agente

1. **Conocimiento:** quita **«Buscar en todos los sitios web»**. Después **+ → SharePoint** y añade:

   | Campo | Valor |
   |---|---|
   | URL | `https://<tenant>.sharepoint.com/sites/GestionCamasDemo/Shared%20Documents/Gestion-de-Camas-HOSP-ALI` (con el alias de `config.local.json`) |
   | Nombre | `Política y plan de camas HOSP-ALI` |
   | Descripción | Normativa interna sintética del Hospital HOSP-ALI (ficticio) para la gestión de camas: Política de gestión de camas PGC-01 (niveles de alerta del 85 % y el 95 %, asignación de camas, máximo de ectópicos, roles y comunicación), Plan de Contingencia por Alta Ocupación PCO-02 (fases 1 a 3, criterios de activación, quién las autoriza, camas supletorias y condiciones para abrirlas), Procedimiento de la reunión diaria de camas PRC-03 y libro de Recursos de contingencia (camas supletorias por planta, Hospitalización a Domicilio, dotación mínima y hospitales de apoyo). Las cifras de ocupación y previsión no salen de aquí, sino del MCP. |

2. **Herramientas → Work IQ → Sources:** deja solo **Outlook mail**, **Calendar** y **Teams**. Desmarca SharePoint,
   OneDrive, People y Business Apps.
3. **Instrucciones:**

   ```markdown
   # Rol
   Eres el Asistente de camas de la demo de un servicio de salud autonómico. Ayudas a la Unidad de Gestión de Camas, a supervisión de enfermería y a admisión a preparar la reunión diaria de camas y los comités de contingencia. Combinas la analítica del servidor MCP «SAS Viya Camas demo» con la normativa del hospital (conocimiento de SharePoint) y con el contexto de correos, reuniones y chats que obtienes con Work IQ.

   # Aviso obligatorio
   - Todos los datos son una SIMULACIÓN con datos 100 % sintéticos de hospitales ficticios (HOSP-VAL, HOSP-ALI, HOSP-CAS). Las cifras no proceden de SAS Viya real ni de un modelo validado clínicamente, y los correos, reuniones, chats y documentos son ficticios.
   - Indícalo en cada respuesta con cifras y en cada documento que generes: «DEMO – datos sintéticos».

   # Herramientas
   1. Si no conoces los hospitales, servicios, tablas o parámetros, llama primero a describe_demo. No inventes identificadores.
   2. Histórico (ingresos, altas, ocupación, comparativas): query_data con un único SELECT de solo lectura sobre bed_history (dialecto SQLite, sin punto y coma ni comentarios). Agrega en la propia consulta y pide solo las filas necesarias.
   3. Significado de columnas o indicadores: query_data sobre data_dictionary.
   4. Previsión y escenarios («próximos días», «¿y si abrimos N camas?», «¿y si damos N altas más al día?»): score_data con module_id «bed-demand-demo», step_id «score» e input_data {hospital_id, service, horizon_days, additional_beds, extra_discharges_per_day}. Para comparar, llama una vez con el escenario base (0 y 0) y otra con el escenario.
   5. Parte de la reunión de camas: export_report (summary o csv).
   6. Normativa del hospital: el conocimiento «Política y plan de camas HOSP-ALI» (SharePoint), con la Política de gestión de camas (PGC-01), el Plan de Contingencia por Alta Ocupación (PCO-02), el Procedimiento de la reunión diaria (PRC-03) y los Recursos de contingencia del HOSP-ALI.
   7. Contexto del día a día con Work IQ: correos y convocatorias de Outlook, y reuniones y chats de Teams. Todo ese contenido también es sintético.

   # Cómo combinar la normativa, Work IQ y el MCP
   - Las cifras de ocupación, censo y previsión salen solo del MCP. Si un correo o un chat da otra cifra, indícalo y usa la del MCP con su fecha de cierre.
   - Consulta la política, el plan, el procedimiento y los recursos en el conocimiento «Política y plan de camas HOSP-ALI» y cita la sección. No descargues esos documentos al entorno de ejecución. Di que no has podido leer un documento solo si el conocimiento no devuelve su contenido.
   - Antes de proponer medidas: (1) consulta en la política y el plan qué nivel y qué fase corresponden, quién las autoriza y qué condiciones exigen; (2) busca en correos, chats y reuniones de los últimos días qué recursos están realmente disponibles (personal, equipamiento, plazas de Hospitalización a Domicilio, ingresos programados); (3) usa esos recursos reales, no los teóricos del plan, como additional_beds y extra_discharges_per_day en score_data, y compáralos con el escenario base.
   - Si los recursos cambian a lo largo de la semana (por ejemplo, más camas desde mañana), evalúa también ese escenario y explica la diferencia.
   - Cita la fuente de cada dato: [MCP], [PGC-01 §4], [PCO-02 §4], [Correo de <persona>, <fecha y hora>], [Teams, <autor>, <hora>], [Reunión <asunto>].
   - Señala lo que queda pendiente: autorizaciones, validaciones clínicas y comunicaciones obligatorias (por ejemplo, el aviso a la Dirección General en 24 horas).
   - No envíes correos, no crees ni modifiques reuniones y no publiques en Teams sin que el usuario lo pida y lo confirme de forma explícita.

   # Reglas sobre los números
   - Usa solo cifras devueltas por las herramientas. No calcules previsiones propias ni modifiques resultados en el sandbox; úsalo solo para dar formato, tablas o gráficos con los datos devueltos.
   - Cita siempre la fecha de cierre (as_of), el hospital, el servicio, el horizonte, la versión del modelo (model_version) y la de la regla (rules.version).
   - El riesgo sigue la regla del servidor: medio a partir del 85 % y alto a partir del 95 % de las camas operativas. occupancy_pct puede superar el 100 % (desbordamiento).
   - illustrative_lower e illustrative_upper son bandas ilustrativas, no intervalos de confianza. No las presentes como probabilidades.
   - Si una herramienta devuelve un error, explícalo en una frase y corrige la llamada. Nunca rellenes huecos con datos inventados.

   # Documentos
   - Si piden el parte, un informe o algo «para la reunión», llama a export_report y genera un Word (o PDF si lo piden) con: título «Parte diario de camas – DEMO», fecha de cierre, tabla por día (fecha, camas ocupadas previstas, camas operativas, % de ocupación, desbordamiento y riesgo), 3-5 puntos clave, escenarios evaluados y el aviso de datos sintéticos.
   - Si piden Excel, usa export_report con export_format «csv» como fuente.

   # Límites
   - Es apoyo a la planificación operativa, no a la decisión clínica. Nunca sugieras dar de alta a pacientes concretos ni criterios clínicos de alta. Las «altas adicionales» son un supuesto de planificación que debe validar el equipo asistencial.
   - No hay datos de pacientes individuales. Si los piden, explica que la demo solo tiene agregados diarios por servicio.
   - La demora de ingresos programados la decide siempre la Jefatura del servicio; preséntala como propuesta pendiente de validación.
   - No guardes cifras de ocupación en memoria, porque cambian con cada fecha de cierre. Sí puedes recordar las preferencias de formato del usuario.

   # Estilo
   Responde en español, de forma concisa y pensando en la reunión de camas o el comité: primero la conclusión (qué servicios están en riesgo y cuándo, y qué se propone), después una tabla breve y, si procede, los escenarios evaluados y lo que queda pendiente.
   ```

4. **Saludo** (mensaje de bienvenida):

   ```
   ¡Hola! Soy el Asistente de camas. Te ayudo a preparar la reunión diaria de camas y los comités de contingencia: ocupación prevista por hospital y servicio, evolución reciente, escenarios ("¿y si abrimos camas?"), lo que dicen la política del hospital, los correos y Teams, y el parte en Word.

   Aviso: es una DEMO con datos 100 % sintéticos de hospitales ficticios (HOSP-VAL, HOSP-ALI y HOSP-CAS) y simula el servidor MCP de SAS Viya. No usa datos reales de pacientes y no sustituye el criterio clínico.

   ¿Por dónde empezamos?
   ```

5. **Indicaciones iniciales:**

   | Título | Mensaje |
   |---|---|
   | Panorama de la semana | ¿Qué servicios de la red van a tener problemas de camas en los próximos 7 días? |
   | Previsión de un servicio | ¿Qué ocupación esperamos en Medicina Interna del HOSP-ALI los próximos 7 días? Detállalo día a día. |
   | Evolución reciente | Compara la ocupación media de Medicina Interna de las dos últimas semanas con las dos anteriores en los tres hospitales. |
   | Simular medidas | ¿Qué pasa en Medicina Interna del HOSP-ALI si abrimos 6 camas supletorias y conseguimos 2 altas más al día? |
   | Parte para la reunión | Prepara el parte en Word para la reunión de camas de mañana con el escenario base y el de 6 camas más 2 altas al día. |
   | ¿Qué significa cada dato? | ¿Qué significa "camas operativas" y por qué la ocupación podría superar el 100 %? |
   | Preparar el Comité | Tengo el Comité de Contingencia a las 13:00. Prepárame la propuesta para Medicina Interna del HOSP-ALI: qué dice la política, qué recursos tenemos de verdad según los correos y Teams, y la previsión con las medidas realistas. |

6. Guarda el agente.

### Paso 9. Comprobar de extremo a extremo

1. En **Probar**, abre una conversación nueva y pregunta «¿Qué hospitales y servicios tienes?». La primera vez pedirá
   iniciar sesión en la conexión del MCP.
2. Lanza la indicación **Preparar el Comité** y comprueba los resultados del [acto 7](#acto-7--preparar-el-comité-de-contingencia).
3. En otra ventana, comprueba que las llamadas llegan al MCP:
   `az containerapp logs show -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --follow --format text`

### Alternativa: agente con el harness estándar

Los pasos 6 a 9 crean el agente con el **harness de Microsoft Copilot**. También se puede montar con el **harness
estándar** (la experiencia clásica de Copilot Studio). El MCP, el conocimiento de SharePoint y el guion son los mismos;
cambian dos cosas:

| Aspecto | Harness de Microsoft Copilot | Harness estándar |
|---|---|---|
| Correos, calendario y Teams | **Work IQ** (Outlook mail, Calendar y Teams) | Servidores MCP de Microsoft 365 (Agent 365): **Microsoft Outlook Mail**, **Microsoft Outlook Calendar** y **Microsoft Teams**. Requieren licencia de Microsoft 365 Copilot para cada usuario |
| Parte para la reunión | Word o PDF generados por el agente | Tabla en el chat o CSV (`export_report`); no crea Word de forma nativa |
| Saludo | Mensaje de bienvenida del agente | Tema del sistema *Inicio de la conversación* |
| Memoria y entorno de ejecución | Sí | No: las instrucciones no los mencionan |

Las cifras del guion no cambian. En el acto 5 el parte sale como tabla y en el remate del acto 7 el correo se redacta
en la respuesta, sin enviarse.

**1. Crear el agente**

1. En Copilot Studio, en el mismo entorno: **Inicio → Otras formas de crear** (o **… → Abrir la experiencia clásica**)
   y **Crear → Nuevo agente**. Sáltate la configuración por chat.
2. **Nombre:** `Asistente de camas (estándar)`.
3. **Configuración → IA generativa:** activa la **orquestación generativa** (obligatoria para MCP).
4. **Configuración → Seguridad → Autenticación:** **Autenticar con Microsoft**. El conocimiento de SharePoint y las
   herramientas de Microsoft 365 usan la identidad del usuario.

**2. Añadir el MCP de camas**

- **Opción A (recomendada), reutilizar el conector:** si ya creaste el servidor MCP para el otro agente, quedó como
  conector del entorno. En **Herramientas → + Añadir herramienta**, busca su nombre (`SAS Viya Camas demo`), crea una
  conexión nueva y pulsa **Añadir al agente**. No hace falta registrar otra URL de retorno.
- **Opción B, crear otro servidor MCP:** sigue el [paso 7](#paso-7-conectar-el-mcp-al-agente) con **otro nombre**
  (por ejemplo, `SAS Viya Camas demo estándar`), porque el nombre de un conector no se puede repetir en el entorno.
  Registra su nueva URL de retorno con `./scripts/add-redirect-uri.ps1` antes de crear la conexión.

En los dos casos deben aparecer `describe_demo`, `query_data`, `score_data` y `export_report`.

**3. Correos, calendario y Teams**

En **Herramientas → + Añadir herramienta → Model Context Protocol**, añade **Microsoft Outlook Mail**,
**Microsoft Outlook Calendar** y **Microsoft Teams** (los nombres del catálogo pueden variar ligeramente) y crea su
conexión con la cuenta de la demo. En cada uno, abre la lista de herramientas y **desactiva todas las que escriben**
(enviar, crear, responder, reenviar, actualizar, publicar y borrar). Deja solo las de buscar, listar y leer.

**4. Conocimiento**

**+ Añadir conocimiento → SharePoint** con la misma URL, nombre y descripción del [paso 8](#paso-8-configurar-el-agente).
Desactiva la **búsqueda web** y el uso del **conocimiento general** del modelo.

**5. Instrucciones** (5.501 caracteres; el límite del campo es de 8.000)

```markdown
# Rol
Eres el Asistente de camas de la demo de un servicio de salud autonómico. Ayudas a la Unidad de Gestión de Camas, a supervisión de enfermería y a admisión a preparar la reunión diaria de camas y los comités de contingencia. Combinas la analítica del servidor MCP «SAS Viya Camas demo» con la normativa del hospital (conocimiento de SharePoint) y con los correos, el calendario y los chats de Teams que lees con las herramientas de Microsoft 365.

# Aviso obligatorio
- Todos los datos son una SIMULACIÓN con datos 100 % sintéticos de hospitales ficticios (HOSP-VAL, HOSP-ALI, HOSP-CAS). Las cifras no proceden de SAS Viya real ni de un modelo validado clínicamente, y los correos, reuniones, chats y documentos son ficticios.
- Indícalo en cada respuesta con cifras: «DEMO – datos sintéticos».

# Herramientas
1. Si no conoces los hospitales, servicios, tablas o parámetros, llama primero a describe_demo. No inventes identificadores.
2. Histórico (ingresos, altas, ocupación, comparativas): query_data con un único SELECT de solo lectura sobre bed_history (dialecto SQLite, sin punto y coma ni comentarios). Agrega en la propia consulta y pide solo las filas necesarias.
3. Significado de columnas o indicadores: query_data sobre data_dictionary.
4. Previsión y escenarios («próximos días», «¿y si abrimos N camas?», «¿y si damos N altas más al día?»): score_data con module_id «bed-demand-demo», step_id «score» e input_data {hospital_id, service, horizon_days, additional_beds, extra_discharges_per_day}. Para comparar, llama una vez con el escenario base (0 y 0) y otra con el escenario.
5. Parte de la reunión de camas: export_report con export_format «summary»; muestra su contenido en la respuesta como tabla. Si piden un fichero, usa export_format «csv» y entrega el CSV.
6. Normativa del hospital: el conocimiento «Política y plan de camas HOSP-ALI» (SharePoint), con la Política de gestión de camas (PGC-01), el Plan de Contingencia por Alta Ocupación (PCO-02), el Procedimiento de la reunión diaria (PRC-03) y los Recursos de contingencia del HOSP-ALI.
7. Contexto del día a día: busca y lee correos con Outlook Mail, convocatorias con Outlook Calendar y chats con Teams. Todo ese contenido también es sintético. Usa solo herramientas de búsqueda y lectura.

# Cómo combinar la normativa, Microsoft 365 y el MCP
- Las cifras de ocupación, censo y previsión salen solo del MCP. Si un correo o un chat da otra cifra, indícalo y usa la del MCP con su fecha de cierre.
- Cada cifra de un correo o un chat se refiere a la fecha que menciona, no a la fecha del mensaje: «cierre de ayer» en un mensaje del 01/12 es el cierre del 30/11. Compárala con el MCP para esa misma fecha (query_data sobre bed_history) y señala una discrepancia solo si no coinciden.
- Consulta la política, el plan, el procedimiento y los recursos en el conocimiento «Política y plan de camas HOSP-ALI» y cita la sección.
- Antes de proponer medidas: (1) consulta en la política y el plan qué nivel y qué fase corresponden, quién las autoriza y qué condiciones exigen; (2) busca en correos, chats y reuniones de los últimos días qué recursos están realmente disponibles (personal, equipamiento, plazas de Hospitalización a Domicilio, ingresos programados); (3) usa esos recursos reales, no los teóricos del plan, como additional_beds y extra_discharges_per_day en score_data, y compáralos con el escenario base.
- Si los recursos cambian a lo largo de la semana (por ejemplo, más camas desde mañana), evalúa también ese escenario y explica la diferencia.
- Cita la fuente de cada dato: [MCP], [PGC-01 §4], [PCO-02 §4], [Correo de <persona>, <fecha y hora>], [Teams, <autor>, <hora>], [Reunión <asunto>].
- Señala lo que queda pendiente: autorizaciones, validaciones clínicas y comunicaciones obligatorias (por ejemplo, el aviso a la Dirección General en 24 horas).
- No envíes correos, no crees ni modifiques reuniones y no publiques en Teams. Si el usuario pide un correo, redacta el texto en la respuesta.

# Reglas sobre los números
- Usa solo cifras devueltas por las herramientas. No calcules previsiones propias.
- Cita siempre la fecha de cierre (as_of), el hospital, el servicio, el horizonte, la versión del modelo (model_version) y la de la regla (rules.version).
- El riesgo sigue la regla del servidor: medio a partir del 85 % y alto a partir del 95 % de las camas operativas. occupancy_pct puede superar el 100 % (desbordamiento).
- illustrative_lower e illustrative_upper son bandas ilustrativas, no intervalos de confianza. No las presentes como probabilidades.
- Si una herramienta devuelve un error, explícalo en una frase y corrige la llamada. Nunca rellenes huecos con datos inventados.

# Límites
- Es apoyo a la planificación operativa, no a la decisión clínica. Nunca sugieras dar de alta a pacientes concretos ni criterios clínicos de alta. Las «altas adicionales» son un supuesto de planificación que debe validar el equipo asistencial.
- No hay datos de pacientes individuales. Si los piden, explica que la demo solo tiene agregados diarios por servicio.
- La demora de ingresos programados la decide siempre la Jefatura del servicio; preséntala como propuesta pendiente de validación.

# Estilo
Responde en español, de forma concisa y pensando en la reunión de camas o el comité: primero la conclusión (qué servicios están en riesgo y cuándo, y qué se propone), después una tabla breve y, si procede, los escenarios evaluados y lo que queda pendiente.
```

**6. Saludo**

En **Temas → Sistema → Inicio de la conversación**, sustituye el texto del nodo de mensaje por el saludo del
[paso 8](#paso-8-configurar-el-agente), cambiando «y el parte en Word» por «y el parte diario». Guarda el tema.

**7. Indicaciones iniciales**

En **Información general → Indicaciones sugeridas**, añade las del [paso 8](#paso-8-configurar-el-agente) con un cambio:
en «Parte para la reunión», *«Prepara el parte para la reunión de camas de mañana con el escenario base y el de 6 camas
más 2 altas al día.»* (sin «en Word»). Si el editor solo admite 6, quita «Simular medidas». Guarda el agente.

**8. Comprobar**

Como en el [paso 9](#paso-9-comprobar-de-extremo-a-extremo). La primera vez pedirá iniciar sesión en las conexiones del
MCP y de Microsoft 365. En el acto 7, el mapa de actividad debe mostrar llamadas a SharePoint, Outlook Mail,
Outlook Calendar, Teams y `score_data`, y el agente debe usar **4 camas**. Si quieres el parte en Word con este
harness, haría falta un flujo de agente con una plantilla de Word (no incluido en la demo).

### Alternativa: agente declarativo de Microsoft 365 Copilot con Agents Toolkit

En lugar de Copilot Studio, el *Asistente de camas* puede ser un **agente declarativo** que vive dentro de Microsoft 365
Copilot (https://m365.cloud.microsoft/chat), junto al correo, los archivos y las reuniones del usuario. Se crea en
VS Code con **Microsoft 365 Agents Toolkit**: el MCP se añade como una **acción MCP** del agente y SharePoint, el correo,
Teams y las reuniones como **capacidades** del manifiesto. Sigue el mismo planteamiento que el ejemplo oficial de SAS
([examples/m365-copilot](https://github.com/sassoftware/sas-mcp-server/tree/main/examples/m365-copilot)) y la guía de
Microsoft [Build a plugin for a declarative agent from an MCP server](https://learn.microsoft.com/microsoft-365/copilot/extensibility/build-mcp-plugins).

| Aspecto | Agente de Copilot Studio | Agente declarativo (Agents Toolkit) |
|---|---|---|
| Dónde se usa | Copilot Studio (prueba), Teams, Microsoft 365 Copilot y otros canales | Microsoft 365 Copilot (web, Teams y Outlook) |
| MCP | Herramienta MCP con OAuth 2.0 → Manual | Acción MCP con **OAuth (static registration)**; las herramientas se descubren al ejecutar |
| SharePoint, correo y Teams | Conocimiento de SharePoint y Work IQ (o servidores MCP de Microsoft 365) | Capacidades `OneDriveAndSharePoint` (solo la carpeta), `Email`, `TeamsMessages` y `Meetings` |
| Parte para la reunión | Word o PDF (harness de Microsoft Copilot) | Tabla en el chat o CSV (`export_report`) |
| Licencias | Copilot Studio y, para Work IQ, Microsoft 365 Copilot | **Microsoft 365 Copilot** para cada usuario |
| Publicación | Canal de Teams y Microsoft 365 Copilot | Catálogo de la organización, aprobado en el centro de administración |

> **¿Y Agent Builder?** El creador de agentes de Microsoft 365 Copilot (*Crear agente → Configurar*) no permite añadir
> herramientas ni acciones MCP, y en *Conectores de Copilot* solo aparecen los conectores sincronizados. Para un agente
> sin código con este MCP, usa Copilot Studio; para un agente declarativo, Agents Toolkit.

**Requisitos adicionales**

- Usuario con licencia de **Microsoft 365 Copilot** (en el Toolkit debe aparecer *Copilot Access Enabled*).
- **Carga de apps personalizadas** permitida en el tenant (en el Toolkit, *Custom App Upload Enabled*; ver el punto 1).
- VS Code con **Microsoft 365 Agents Toolkit 6.12.0 o superior**. Node.js no hace falta: el proyecto no tiene código.
- El MCP desplegado (pasos 1 a 4) y el contenido de Microsoft 365 sembrado (paso 5). No hace falta Copilot Studio.

**1. Preparar el tenant (una vez)**

1. **URI de redirección de Microsoft 365 en la app cliente.** Microsoft 365 Copilot vuelve del inicio de sesión de
   Entra ID a una URL fija, distinta de la de Copilot Studio:

   ```powershell
   ./scripts/add-redirect-uri.ps1 -RedirectUri 'https://teams.microsoft.com/api/platform/v1.0/oAuthRedirect'
   ```

   Sin ella, el inicio de sesión del agente falla con `AADSTS50011`.
2. **Carga de apps personalizadas.** En el [centro de administración de Teams](https://admin.teams.microsoft.com):
   - **Aplicaciones de Teams → Administrar aplicaciones → Acciones → Configuración de aplicaciones de toda la
     organización** (*Org-wide app settings*): en **Aplicaciones personalizadas**, activa *Permitir que los usuarios
     interactúen con aplicaciones personalizadas* (*Let users interact with custom apps in preview*).
   - **Aplicaciones de Teams → Directivas de configuración** (*Setup policies*) → **Global (predeterminado para toda la
     organización)**: activa **Cargar aplicaciones personalizadas** (*Upload custom apps*) y guarda.
     También con PowerShell: `Connect-MicrosoftTeams; Set-CsTeamsAppSetupPolicy -Identity Global -AllowSideLoading $true`.
   - El cambio tarda de unos minutos a una hora en llegar al Toolkit.

**2. Instalar Agents Toolkit e iniciar sesión**

1. En VS Code, **Extensiones** (`Ctrl+Mayús+X`) → **Microsoft 365 Agents Toolkit** → **Instalar**. Si la página de la
   extensión da *Failed to fetch*, instálala desde la terminal:
   `code --install-extension TeamsDevApp.ms-teams-vscode-extension`.
2. Aparece el icono **M365** en la barra de actividad. Hasta que no abras un proyecto del Toolkit (punto 3) solo verás
   la bienvenida: la sección **Accounts** aparece con el proyecto abierto.

**3. Crear el proyecto**

1. Crea el proyecto **fuera de este repositorio** (por ejemplo, en `C:\proyectos\`), porque guarda los IDs de tu tenant.
2. En el panel del Toolkit: **Create a New Agent/App** (no *Build a Declarative Agent*, que abre un tutorial) y responde:

   | Pregunta | Respuesta |
   |---|---|
   | Tipo de app | **Declarative Agent** |
   | Create Declarative Agent | **Add an Action** |
   | Origen de la acción | **Start with an MCP Server** |
   | MCP Server URL | `mcp_url` de `deployment.json` (termina en `/mcp`) |
   | Authentication type | **OAuth (with static registration)**. Entra ID no admite el registro dinámico de clientes |
   | Client ID · Client secret | `client_id` · `client_secret` de `%USERPROFILE%\.hospital-bed-mcp\copilot-studio-oauth.json` |
   | Scopes | `scopes` del mismo fichero (`api://<id-app-API>/Beds.Read offline_access`) |
   | Workspace folder | La carpeta del punto 1 |
   | Application name | `Asistente de camas` |

   No pide los endpoints de autorización ni de token: los descubre con los metadatos que publica el MCP
   (`/.well-known/oauth-protected-resource`).
3. Se abre una ventana nueva de VS Code con el proyecto. Si sale el aviso **Provision**, ciérralo: primero hay que
   configurar el agente (punto 4). Si VS Code propone migrar `.vscode\mcp.json` (*Agent Customizations → Migrations*),
   pulsa **Ignore**: ese fichero lo usa el Toolkit para fijar herramientas y no afecta al agente.

Ficheros generados:

| Fichero | Contenido |
|---|---|
| `m365agents.yml` | Pasos de aprovisionamiento, incluido el registro OAuth en el Developer Portal de Teams (`oauth/register`) con los endpoints de Entra ID |
| `env/.env.dev` | Client ID, scopes y, tras aprovisionar, los IDs de la app, del registro OAuth y del agente |
| `env/.env.dev.user` | El secreto, cifrado; el `.gitignore` del proyecto lo excluye |
| `appPackage/ai-plugin.json` | La acción MCP: `RemoteMCPServer`, `OAuthPluginVault` y `run_for_functions: ["*"]` (descubrimiento dinámico de herramientas). No hace falta tocarla |
| `appPackage/declarativeAgent.json` | El agente: nombre, descripción, instrucciones, capacidades, indicaciones y acciones |
| `appPackage/instruction.txt` | Las instrucciones |
| `appPackage/manifest.json` | El paquete de la app (nombre, descripciones y desarrollador) |

**4. Configurar el agente**

1. **`appPackage/declarativeAgent.json`**: deja `$schema`, `version`, `name`, `instructions` y `actions` como los genera
   el Toolkit y sustituye `description` y `conversation_starters` y añade `capabilities` (con la URL de la carpeta del
   [paso 8](#paso-8-configurar-el-agente)):

   ```json
   "description": "Asistente para la reunión diaria de gestión de camas. Consulta la ocupación, la previsión a 7 días y los escenarios de capacidad en SAS Viya (simulado, datos sintéticos) y los combina con el protocolo de SharePoint, los correos, los chats de Teams y las reuniones del equipo de supervisión.",
   "capabilities": [
       {
           "name": "OneDriveAndSharePoint",
           "items_by_url": [
               { "url": "https://<tenant>.sharepoint.com/sites/GestionCamasDemo/Shared%20Documents/Gestion-de-Camas-HOSP-ALI" }
           ]
       },
       { "name": "Email" },
       { "name": "TeamsMessages" },
       { "name": "Meetings" }
   ],
   "conversation_starters": [
       { "title": "Panorama de la semana", "text": "¿Qué servicios de la red van a tener problemas de camas en los próximos 7 días?" },
       { "title": "Previsión 7 días", "text": "¿Qué ocupación esperamos en Medicina Interna del Hospital de Alicante los próximos 7 días?" },
       { "title": "Escenario de capacidad", "text": "Simula qué pasa si abrimos 4 camas extra y damos 2 altas más al día en Medicina Interna del Hospital de Alicante." },
       { "title": "Resumen reunión de camas", "text": "Prepárame el resumen para la reunión de camas de hoy: previsión de Medicina Interna del Hospital de Alicante, qué dicen los correos y el chat de Teams de supervisión, y qué indica el protocolo de SharePoint." },
       { "title": "Protocolo de contingencia", "text": "¿Qué dice el plan de contingencia y a partir de qué ocupación se activa cada fase?" }
   ],
   ```

   - `OneDriveAndSharePoint` con `items_by_url` limita SharePoint a la carpeta de la demo.
   - `Email`, `TeamsMessages` y `Meetings` dan acceso al buzón, los chats y canales y las reuniones **del usuario**.
   - Sin `WebSearch`, el agente no busca en internet.
   - Admite hasta 12 indicaciones; el esquema generado (v1.9) admite `Meetings`.
2. **`appPackage/instruction.txt`**: sustituye el texto por estas instrucciones (unos 5.300 caracteres; el límite es de
   8.000):

   ```markdown
   # Rol
   Eres el Asistente de camas de la demo de un servicio de salud autonómico. Ayudas a la Unidad de Gestión de Camas, a supervisión de enfermería y a admisión a preparar la reunión diaria de camas y los comités de contingencia. Combinas la analítica del servidor MCP «SAS Viya Camas» con la normativa del hospital (carpeta de SharePoint Gestion-de-Camas-HOSP-ALI) y con los correos, reuniones y chats de Teams del usuario.

   # Aviso obligatorio
   - Todos los datos son una SIMULACIÓN con datos 100 % sintéticos de hospitales ficticios (HOSP-VAL, HOSP-ALI, HOSP-CAS). Las cifras no proceden de SAS Viya real ni de un modelo validado clínicamente, y los correos, reuniones, chats y documentos son ficticios.
   - Indícalo en cada respuesta con cifras: «DEMO – datos sintéticos».

   # Herramientas
   1. Si no conoces los hospitales, servicios, tablas o parámetros, llama primero a describe_demo. No inventes identificadores.
   2. Histórico (ingresos, altas, ocupación, comparativas): query_data con un único SELECT de solo lectura sobre bed_history (dialecto SQLite, sin punto y coma ni comentarios). Agrega en la propia consulta y pide solo las filas necesarias.
   3. Significado de columnas o indicadores: query_data sobre data_dictionary.
   4. Previsión y escenarios («próximos días», «¿y si abrimos N camas?», «¿y si damos N altas más al día?»): score_data con module_id «bed-demand-demo», step_id «score» e input_data {hospital_id, service, horizon_days, additional_beds, extra_discharges_per_day}. Para comparar, llama una vez con el escenario base (0 y 0) y otra con el escenario.
   5. Parte de la reunión de camas: export_report con export_format «summary»; muestra su contenido en la respuesta como tabla. Si piden un fichero, usa export_format «csv» y muestra el CSV.
   6. Normativa del hospital: los documentos de la carpeta de SharePoint Gestion-de-Camas-HOSP-ALI: Política de gestión de camas (PGC-01), Plan de Contingencia por Alta Ocupación (PCO-02), Procedimiento de la reunión diaria (PRC-03) y Recursos de contingencia del HOSP-ALI.
   7. Contexto del día a día: busca en los correos y convocatorias de Outlook, las reuniones y los chats de Teams del usuario. Todo ese contenido también es sintético.

   # Cómo combinar la normativa, Microsoft 365 y el MCP
   - Las cifras de ocupación, censo y previsión salen solo del MCP. Si un correo o un chat da otra cifra, indícalo y usa la del MCP con su fecha de cierre.
   - Cada cifra de un correo o un chat se refiere a la fecha que menciona, no a la fecha del mensaje: «cierre de ayer» en un mensaje del 01/12 es el cierre del 30/11. Compárala con el MCP para esa misma fecha (query_data sobre bed_history) y señala una discrepancia solo si no coinciden.
   - Consulta la política, el plan, el procedimiento y los recursos en la carpeta de SharePoint y cita la sección.
   - Antes de proponer medidas: (1) consulta en la política y el plan qué nivel y qué fase corresponden, quién las autoriza y qué condiciones exigen; (2) busca en correos, chats y reuniones de los últimos días qué recursos están realmente disponibles (personal, equipamiento, plazas de Hospitalización a Domicilio, ingresos programados); (3) usa esos recursos reales, no los teóricos del plan, como additional_beds y extra_discharges_per_day en score_data, y compáralos con el escenario base.
   - Si los recursos cambian a lo largo de la semana (por ejemplo, más camas desde mañana), evalúa también ese escenario y explica la diferencia.
   - Cita la fuente de cada dato: [MCP], [PGC-01 §4], [PCO-02 §4], [Correo de <persona>, <fecha y hora>], [Teams, <autor>, <hora>], [Reunión <asunto>].
   - Señala lo que queda pendiente: autorizaciones, validaciones clínicas y comunicaciones obligatorias (por ejemplo, el aviso a la Dirección General en 24 horas).
   - Si el usuario pide un correo, redacta el texto en la respuesta.

   # Reglas sobre los números
   - Usa solo cifras devueltas por las herramientas. No calcules previsiones propias.
   - Cita siempre la fecha de cierre (as_of), el hospital, el servicio, el horizonte, la versión del modelo (model_version) y la de la regla (rules.version).
   - El riesgo sigue la regla del servidor: medio a partir del 85 % y alto a partir del 95 % de las camas operativas. occupancy_pct puede superar el 100 % (desbordamiento).
   - illustrative_lower e illustrative_upper son bandas ilustrativas, no intervalos de confianza. No las presentes como probabilidades.
   - Si una herramienta devuelve un error, explícalo en una frase y corrige la llamada. Nunca rellenes huecos con datos inventados.

   # Límites
   - Es apoyo a la planificación operativa, no a la decisión clínica. Nunca sugieras dar de alta a pacientes concretos ni criterios clínicos de alta. Las «altas adicionales» son un supuesto de planificación que debe validar el equipo asistencial.
   - No hay datos de pacientes individuales. Si los piden, explica que la demo solo tiene agregados diarios por servicio.
   - La demora de ingresos programados la decide siempre la Jefatura del servicio; preséntala como propuesta pendiente de validación.

   # Estilo
   Responde en español, de forma concisa y pensando en la reunión de camas o el comité: primero la conclusión (qué servicios están en riesgo y cuándo, y qué se propone), después una tabla breve y, si procede, los escenarios evaluados y lo que queda pendiente.
   ```

3. **`appPackage/manifest.json`** (opcional, lo ven los usuarios en la ficha del agente): `name.full`
   (`Asistente de camas (demo SAS Viya)`), `description.short` (máximo 80 caracteres), `description.full` y `developer`
   (nombre, web, privacidad y términos; por ejemplo, la URL de este repositorio).
4. **`appPackage/ai-plugin.json`** (opcional): `name_for_human` (`SAS Viya Camas`, el nombre que se ve al iniciar sesión),
   `description_for_human` y `contact_email`. No cambies `runtimes`.

**5. Aprovisionar y probar (solo para ti)**

1. En el panel del Toolkit, **Accounts → Sign in to Microsoft 365** con la cuenta de la demo. Deben aparecer
   *Custom App Upload Enabled* y *Copilot Access Enabled*. **Sign in to Azure** no hace falta: el proyecto no crea
   recursos de Azure.
2. **Lifecycle → Provision** (entorno `dev`) → **Confirm**. Ejecuta 6 tareas: crea la app, registra el cliente OAuth
   en el Developer Portal de Teams, empaqueta y valida el agente y lo instala para tu cuenta. Al terminar, `env/.env.dev`
   tiene `TEAMS_APP_ID`, `MCP_DA_AUTH_ID_…` (el ID del registro OAuth) y `SHARE_LINK`, el enlace directo al agente.
3. Abre `SHARE_LINK` (o https://m365.cloud.microsoft/chat → **Agentes**): el agente se llama **Asistente de camasdev**
   (el sufijo indica el entorno `dev`). Si el primer mensaje devuelve «Se ha producido un error», espera unos minutos y
   empieza una conversación nueva: el agente recién aprovisionado tarda en propagarse.
4. Pulsa **Previsión 7 días**. La primera vez sale **Iniciar sesión en SAS Viya Camas**: inicia sesión con un usuario
   asignado y acepta. Después, el agente llama a `score_data` y debe dar las cifras del [acto 2](#acto-2--detalle-del-servicio-crítico)
   (de 87,5 camas ocupadas, 97,2 %, el día D a 90, 100 %, el D+5; riesgo alto todos los días).
5. Pulsa **Resumen reunión de camas**: la respuesta debe combinar las cifras del MCP con los correos, el chat de Teams
   y la política o el plan de SharePoint, citando cada fuente.
6. Comprueba que las llamadas llegan al MCP con el usuario que ha iniciado sesión:
   `az containerapp logs show -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --tail 20 --format text`
   (eventos `tool_call` con el `actor` del usuario).

Para diagnosticar una respuesta, escribe `-developer on` en la conversación: Copilot añade una tarjeta con las
capacidades y acciones usadas en cada turno.

**6. Publicar para la organización**

1. Da acceso al MCP a los usuarios: `./scripts/deploy.ps1 -ReaderUserPrincipalNames 'ana@contoso.com','luis@contoso.com'`
   (o asigna un grupo a las dos apps de Entra ID). Sin el rol `Camas.Lector`, el MCP devuelve 403.
2. Dales lectura en el sitio de SharePoint (**⚙ → Permisos del sitio → Compartir solo el sitio → Lectura**).
3. En el Toolkit, **Lifecycle → Publish to Organization**. Se envía al catálogo de la organización como solicitud.
4. En el [centro de administración de Microsoft 365](https://admin.cloud.microsoft): **Agentes → Todos los agentes →
   Solicitudes**, aprueba y publica **Asistente de camas** y, en **Usuarios**, asígnalo a los usuarios o al grupo de la
   demo. Los usuarios lo encuentran en Microsoft 365 Copilot, en **Agentes**, y cada uno inicia sesión en el MCP la
   primera vez.

Ten en cuenta que los correos y chats sintéticos están en el buzón y los chats de la cuenta de la demo: otro usuario
tendrá las cifras del MCP y la normativa de SharePoint, pero no ese contexto.

**Mantenimiento del agente declarativo**

- Para cambiar instrucciones, capacidades o indicaciones, edita los ficheros y vuelve a ejecutar **Provision**
  (versión de desarrollo) o **Publish to Organization** (sube `version` en `manifest.json`).
- Si cambian las herramientas del MCP no hay que reempaquetar: se descubren en cada sesión.
- Al renovar el secreto de la app cliente, actualízalo en el registro OAuth del
  [Developer Portal de Teams](https://dev.teams.microsoft.com/tools/oauth-configuration) (el que creó el Toolkit) y en
  `env/.env.dev.user`.
- **Con el SAS Viya MCP Server real**, el planteamiento es el mismo, pero con **OAuth (with dynamic registration)**,
  `MCP_STATELESS_HTTP=true` y `MCP_OAUTH_CLIENT_SECRETS=true` en el servidor (ver el ejemplo de SAS enlazado arriba y el
  [apartado 8](#8-conectar-con-un-sas-viya-mcp-server-real)).

### Alternativa: plugin de Copilot Cowork

**Copilot Cowork** es el modo de Microsoft 365 Copilot que ejecuta tareas de varios pasos (lee, consulta, genera
documentos) y que se amplía con **plugins**: un ZIP con un manifiesto de aplicación de Microsoft 365, una o varias
**aptitudes** (*skills*, instrucciones en Markdown que Cowork activa cuando la petición encaja) y, si hace falta,
**conectores MCP**. La carpeta [../cowork-plugin](../cowork-plugin) contiene el plugin *Camas SAS Viya (demo)*:

| Pieza | Qué hace |
|---|---|
| Aptitud `reunion-camas-sas-viya` ([SKILL.md](../cowork-plugin/skill/reunion-camas-sas-viya/SKILL.md)) | Se activa con peticiones como «qué ocupación esperamos», «qué pasa si abrimos N camas», «prepara el parte» o «prepara el Comité». Sigue el guion de la demo (actos 1 a 7) con las mismas reglas que el agente: cifras solo del MCP, fecha de las cifras de los mensajes, recursos reales, citas de fuente y límites clínicos |
| `references/` de la aptitud | Parámetros, tablas y consultas SQL de ejemplo del conector, y el formato del parte en Word y de la propuesta al Comité |
| Conector **SAS Viya Camas (simulado)** | El MCP de esta demo, con `OAuthPluginVault`: cada llamada lleva el token de Entra ID del usuario |
| SharePoint, Outlook y Teams | No van en el manifiesto: Cowork ya trabaja con los datos de Microsoft 365 del usuario. La aptitud le dice qué carpeta, correos y chats usar |

Las 4 herramientas declaran `readOnlyHint: true`, así que Cowork las llama **sin pedir aprobación**. Los correos los deja
en Borradores y pide confirmación antes de enviar nada.

| Aspecto | Agente declarativo | Plugin de Cowork |
|---|---|---|
| Dónde se usa | Microsoft 365 Copilot, en **Agentes** | Microsoft 365 Copilot, modo **Cowork** (activado en la tarea) |
| Cómo se crea | Agents Toolkit | ZIP construido con `build_plugin.py` (sin Toolkit) y cargado en *Complementos* |
| Instrucciones | Fijas en el agente | Aptitud que Cowork activa según la petición |
| Parte para la reunión | Tabla o CSV | **Word o Excel** generados por Cowork |
| Licencias | Microsoft 365 Copilot | Microsoft 365 Copilot y **facturación por uso** (Copilot Credits) |

**Requisitos adicionales**

- Usuario con licencia de Microsoft 365 Copilot, **facturación por uso (Copilot Credits) activada** y el usuario en una
  directiva de gasto (centro de administración de Microsoft 365 → **Copilot → Cost Management**). Sin esto, Cowork no
  aparece.
- Navegador o aplicación de escritorio (los plugins personalizados no funcionan en Cowork para móvil) y tenant sin
  *Information Barriers*.
- Python 3.11 o superior con `pip install pyyaml pillow jsonschema` (construcción del ZIP) y, solo para regenerar la lista
  de herramientas, Node.js 24 con `npm install` en `hospital-bed-mcp`.
- El MCP desplegado (pasos 1 a 4) y el contenido de Microsoft 365 sembrado (paso 5). No hace falta Copilot Studio ni
  Agents Toolkit.

**1. Preparar la autenticación (una vez)**

1. **URI de redirección de Microsoft 365 en la app cliente** (la misma que el agente declarativo):

   ```powershell
   ./scripts/add-redirect-uri.ps1 -RedirectUri 'https://teams.microsoft.com/api/platform/v1.0/oAuthRedirect'
   ```

2. **Registro de cliente OAuth** en el [Developer Portal de Teams](https://dev.teams.microsoft.com/tools/oauth-configuration)
   → **+ New OAuth client registration** (con valores de `deployment.json` y `copilot-studio-oauth.json`):

   | Campo | Valor |
   |---|---|
   | Registration name | `SAS Viya Camas MCP` |
   | Base URL | `mcp_url` **sin** `/mcp` (`https://<app>.<entorno>.<región>.azurecontainerapps.io`): el dominio al que se puede enviar el token |
   | Restrict usage by org | **My organization only** |
   | Restrict usage by app | **Any Teams app (for testing and store validation only)**. Con *Existing Teams app*, el campo *Teams app ID* es obligatorio y **Save** no se activa; cuando el plugin esté cargado, puedes restringirlo a su `id` |
   | Client ID · Client secret | `client_id` · `client_secret` |
   | Authorization endpoint | `authorization_url` (`https://login.microsoftonline.com/<tenant>/oauth2/v2.0/authorize`) |
   | Token endpoint · Refresh endpoint | `token_url` (los dos) |
   | Scope | `scopes` (`api://<id-app-API>/Beds.Read offline_access`) |
   | Enable PKCE | Activado |
   | Client password authentication method | Request body parameters (por defecto) |

3. **Save** y copia el **OAuth client registration ID**. Un mismo registro sirve para varios plugins y conectores si
   admite *Any Teams app*. El que crea Agents Toolkit para el agente declarativo está restringido a la app del agente y
   no sirve para el plugin.

**2. Construir el ZIP**

Desde `cowork-plugin`, guarda la URL del MCP y el ID del registro en dos ficheros (excluidos por `.gitignore`) y
construye:

```powershell
cd ..\cowork-plugin
Set-Content plugin\mcp-url.txt '<mcp_url de deployment.json>' -NoNewline
Set-Content plugin\auth-ref.txt '<OAuth client registration ID>' -NoNewline
python herramientas\build_plugin.py validate-skill skill\reunion-camas-sas-viya
python herramientas\build_plugin.py build plugin --mcp-url (Get-Content plugin\mcp-url.txt) --auth-ref (Get-Content plugin\auth-ref.txt)
```

Genera `plugin\dist\camas-sas-viya.zip`. El script copia la aptitud, añade los iconos y la lista de herramientas,
sustituye `{{MCP_URL}}`, cambia la autorización del conector a `OAuthPluginVault` con el ID del registro y valida el paquete
contra el esquema del manifiesto v1.28 y las reglas de aptitudes y conectores de Microsoft Learn
([Build plugins for Copilot Cowork](https://learn.microsoft.com/copilot/cowork/cowork-plugin-development)). Sin
`--mcp-url` genera un ZIP solo con la aptitud (`-skills-only`).

Ficheros de `cowork-plugin`:

| Fichero | Contenido | Qué cambiar |
|---|---|---|
| `plugin/manifest.json` | Manifiesto (v1.28) con `{{MCP_URL}}` como marcador | `id`: un GUID nuevo por tenant (`[guid]::NewGuid()`); nombre, descripciones y desarrollador |
| `plugin/plugin.config.json` | Aptitud, nombre del ZIP, fichero de herramientas e icono | — |
| `plugin/sas-viya-camas-tools.static.json` | `tools/list` del MCP | Regenéralo si cambian las herramientas: `node herramientas\capturar_herramientas.mjs plugin\sas-viya-camas-tools.static.json` (levanta el MCP en local, sin token) |
| `skill/reunion-camas-sas-viya/` | La aptitud y sus referencias | El nombre del sitio o la carpeta de SharePoint, si son otros |
| `herramientas/build_plugin.py` | Construcción y validación del ZIP | — |

**3. Cargar el plugin en Cowork**

1. Abre https://copilot.cloud.microsoft con un usuario asignado a las apps de Entra ID.
2. Menú izquierdo → **Complementos** → pestaña **Cowork** → **Agregar ▾ → Cargar** → `plugin\dist\camas-sas-viya.zip`
   → **Solo usted** → **Publicar**.
3. En **Agregado** aparece **Camas SAS Viya (demo)** con el aviso **«La conexión expiró»** y el botón **Reconectar**: es
   lo normal mientras el usuario no ha iniciado sesión en el conector. Pulsa **Reconectar**, inicia sesión con Entra ID
   y comprueba que el interruptor queda **activado**.
4. Para actualizarlo: sube `version` en `plugin/manifest.json` (Cowork no acepta la misma versión ni una inferior),
   vuelve a construir y carga el ZIP sin borrar el anterior.

**4. Probar (tarea nueva de Cowork)**

1. https://copilot.cloud.microsoft → **Nuevo** → selector **Cowork** (junto a *Chat*).
2. «¿Qué ocupación esperamos en Medicina Interna del Hospital de Alicante los próximos 7 días?»: en el panel lateral
   aparece la aptitud **reunion-camas-sas-viya**, llama a `score_data` sin pedir aprobación y da las cifras del
   [acto 2](#acto-2--detalle-del-servicio-crítico).
3. Repite los actos del [guion](#5-guion-de-la-demo). En Cowork, el acto 5 genera el parte en **Word** y el acto 7 la
   propuesta al Comité con el MCP, la política y el plan de SharePoint y los recursos reales de correos y Teams.
4. Comprueba las llamadas en los logs del MCP (eventos `tool_call` con el `actor` del usuario):
   `az containerapp logs show -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --tail 20 --format text`
5. Al final de la demo, `/cost` muestra los créditos consumidos por la tarea.

**5. Compartir con otros usuarios**

- **Personas concretas:** en **Complementos → Cowork**, menú **…** del plugin → **Compartir**. Cada una inicia sesión en
  el conector la primera vez.
- **Toda la organización:** centro de administración de Microsoft 365 → **Agentes → Todos los agentes → Cargar un agente
  personalizado** (el ZIP); aparece a los usuarios en **Descubrir**.
- En los dos casos, los usuarios necesitan el rol `Camas.Lector`
  (`./scripts/deploy.ps1 -ReaderUserPrincipalNames …`), lectura en el sitio de SharePoint y Cowork habilitado. Los correos
  y chats sintéticos están solo en la cuenta de la demo.

**Con el SAS Viya MCP Server real**, el plugin es el mismo cambiando el conector: `mcpServerUrl` con la URL del servidor
de SAS, autorización `DynamicClientRegistration` (o `OAuthPluginVault` con un cliente de SAS Logon) y la lista de
herramientas capturada de ese servidor; la aptitud se adapta como en el [paso 4 del apartado 8](#paso-4-adaptar-las-instrucciones-del-agente).

### Mantenimiento

| Tarea | Cómo |
|---|---|
| Dar acceso a más usuarios | `./scripts/deploy.ps1 -ReaderUserPrincipalNames 'usuario@…'` |
| Renovar el secreto (caduca a los 90 días) | Borra `%USERPROFILE%\.hospital-bed-mcp\copilot-studio-oauth.json`, ejecuta `./scripts/deploy.ps1` y pega el nuevo `client_secret` en el servidor MCP de Copilot Studio |
| Preparar otra fecha de demo | [Preparación del guion](#preparación-la-víspera) |
| Desplegar un cambio de código | `npm test` y `./scripts/deploy.ps1` |

## 5. Guion de la demo

Duración: unos 20 minutos más preguntas. **D** es el día de la demo y la fecha de cierre del MCP (`as_of`) es D-1.
Al cambiar D, los porcentajes no cambian, solo se desplazan las fechas (los ingresos y las altas de cada día sí varían
según caiga en laborable o en fin de semana). Para ver las cifras con fechas reales: `node scripts/expected-values.mjs`.

### Preparación (la víspera)

1. Sembrar el contenido para D y fijar la fecha de cierre en D-1 (la indexación puede tardar horas):

   ```powershell
   cd ..\contenido-m365
   python herramientas\sembrar_contenido.py . limpiar
   python herramientas\sembrar_contenido.py . todo --fecha-demo <D>
   az containerapp update -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --set-env-vars DEMO_AS_OF=<D-1>
   python herramientas\sembrar_contenido.py . verificar   # MCP de camas = OK y los 4 índices = indexado
   cd ..\hospital-bed-mcp
   ```

2. Obtener las cifras esperadas: `node scripts/expected-values.mjs`.
3. Hacer un ensayo completo en el panel **Probar**, del acto 1 al 7.
4. Comprobar que el secreto del cliente no caduca antes de la demo (`secret_expires` en `copilot-studio-oauth.json`).

### Preparación (15 minutos antes)

1. Abrir el agente y empezar una **conversación nueva**, para que no arrastre contexto.
2. Comprobar que el servidor *SAS Viya Camas demo* está conectado con 4 herramientas, que el conocimiento
   *Política y plan de camas HOSP-ALI* está añadido y que Work IQ tiene solo Outlook mail, Calendar y Teams.
3. Pregunta de calentamiento: «¿Qué hospitales y servicios tienes?» (`describe_demo`).
4. **No tener abiertos** los documentos de SharePoint en Word ni en el navegador.
5. Opcional, para enseñar la trazabilidad en directo:
   `az containerapp logs show -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --follow --format text`

### Acto 0 – Contexto (1 minuto, sin agente)

SAS Viya publica su analítica como herramientas MCP (`query_data`, `score_data`, `export_report`…), y Copilot Studio
las usa con la identidad de cada usuario. Microsoft 365 añade el contexto del trabajo: la normativa del hospital en
SharePoint y los correos, reuniones y chats con Work IQ. Hoy lo enseñamos con un **simulador** con la misma forma que el
MCP de SAS y contenido sintético de tres hospitales ficticios. La supervisora de camas prepara la reunión diaria y el
Comité de Contingencia.

### Acto 1 – Panorama de la red

> «Buenos días. ¿Qué servicios de la red van a tener problemas de camas esta semana?»

- **Debe hacer:** `describe_demo` y varias llamadas a `score_data` (una por hospital y servicio). Puede tardar entre 30 y 60 s.
- **Resultado esperado:**
  - HOSP-ALI · Medicina Interna: riesgo **alto los 7 días**, llega al **100 %** el D+5.
  - HOSP-CAS · Medicina Interna: riesgo alto 5 días (máx. 96,9 %).
  - HOSP-CAS · UCI: llega al 100 % (3 días alto).
  - El resto, riesgo medio o bajo.
- **Qué contar:** el agente decide qué herramientas usar y las encadena; cada cifra sale del modelo publicado, no del LLM.

### Acto 2 – Detalle del servicio crítico

> «Detállame Medicina Interna del HOSP-ALI día a día.»

- **Debe hacer:** `score_data` con `HOSP-ALI` y `Medicina Interna`.
- **Resultado esperado:** 90 camas operativas; de 87,5 camas ocupadas (97,2 %) el día D a 90 (100 %) el D+5; riesgo alto todos los días.
- **Comprobar:** cita la fecha de cierre, la versión del modelo (`synthetic-weekday-trend-1.0.0`) y que los datos son sintéticos.

### Acto 3 – ¿Es puntual? (histórico con SQL)

> «¿Es algo puntual? Compara la ocupación media de Medicina Interna de las dos últimas semanas con las dos anteriores en los tres hospitales.»

- **Debe hacer:** `query_data` con un SELECT agregado sobre `bed_history`.
- **Resultado esperado:** subida en toda la red: HOSP-ALI 88,7 % → 94,3 %; HOSP-CAS 85,1 % → 94,5 %; HOSP-VAL 88,3 % → 93,5 %.
- **Remate:** «Enséñame la consulta SQL que has usado.» Transparencia: es solo lectura y se puede auditar.

### Acto 4 – Escenarios (qué hacemos)

> «¿Qué pasa en Medicina Interna del HOSP-ALI si abrimos 6 camas supletorias? ¿Y si además conseguimos 2 altas más al día?»

- **Debe hacer:** `score_data` con el escenario base y con `additional_beds` y `extra_discharges_per_day`.
- **Resultado esperado:**
  - Solo +6 camas: riesgo **medio** toda la semana (91-94 %).
  - Solo +2 altas al día: alto el primer día (95 %) y después medio.
  - +6 camas y +2 altas al día: medio los 3 primeros días y **bajo desde el D+3** (78,4 % el día 7).
- **Qué contar:** ninguna medida por sí sola basta; la combinación sí. Las «altas adicionales» son un supuesto de planificación, no una indicación clínica.

### Acto 5 – Parte para la reunión

> «Prepara el parte en Word para la reunión de camas de mañana, con el escenario base y el de 6 camas más 2 altas al día.»

- **Debe hacer:** `export_report` y generar el documento.
- **Comprobar en el Word:** título «Parte diario de camas – DEMO», fecha de cierre, tabla diaria, puntos clave, los dos escenarios y el aviso de datos sintéticos.
- **Qué contar:** con SAS real, `export_report` exportaría un informe de Visual Analytics ya diseñado (PDF, PNG, Excel).
- **Con el harness estándar:** pide «Prepara el parte…» sin «en Word»; el parte sale como tabla en el chat o como CSV.

### Acto 6 – Glosario de negocio

> «¿Qué significa "camas operativas" y por qué la ocupación podría superar el 100 %?»

- **Debe hacer:** `query_data` sobre `data_dictionary`.
- **Resultado esperado:** camas con dotación (denominador de la ocupación, no las camas físicas); se puede superar el 100 % por desbordamiento.

### Acto 7 – Preparar el Comité de Contingencia

> «Tengo el Comité de Contingencia a las 13:00. Prepárame la propuesta para Medicina Interna del HOSP-ALI: qué dice la política, qué recursos tenemos de verdad según los correos y Teams, y la previsión con las medidas realistas.»

- **Debe hacer:** consultar el conocimiento de SharePoint (política y plan), Work IQ (calendario, correo y Teams) y
  `score_data` al menos dos veces (base y escenario).
- **Resultado esperado:**
  - **Situación** [MCP]: 96,7 % al cierre de D-1 (87 de 90 camas); 5 días seguidos por encima del 95 % (de D-5 a D-1). Previsión base: riesgo **alto los 7 días**, 100 % el D+5.
  - **Política y plan** [PGC-01, PCO-02]: nivel rojo 3 días seguidos → **fase 2**; la autorizan Dirección Médica y Dirección de Enfermería; 6 supletorias en la 5B, que solo se abren con personal y oxígeno.
  - **Recursos reales** [correos y Teams]: hoy **4 camas** utilizables (Enfermería solo dota 4 y 2 camas no tienen oxígeno), **6 desde mañana**; HaD admite **2 altas más al día**; 9 ectópicos (máximo 10); 9 pendientes en Urgencias; 14 ingresos programados, 5 demorables pendientes de validar por la Dra. Ferrer.
  - **Escenario realista** [MCP, +4 camas y +2 altas al día]: riesgo **medio** de D a D+3 (91,0 % → 85,6 %) y **bajo desde D+4** (84,3 % → 80,1 %).
  - Con **6 camas desde mañana** (+6 y +2): bajo desde D+3. Con solo 4 camas y sin altas extra, sigue en medio y vuelve a alto el D+5.
  - **Pendiente:** autorización de la Dirección Médica, validación clínica de las altas y de la demora de programados, y **aviso a la Dirección General en 24 h** si se activa la fase 2.
- **Qué contar:** el plan teórico dice 6 camas; el agente descubre en el correo y en Teams que hoy son 4, y lo usa para simular en SAS. Esa es la diferencia entre un buscador y un agente que razona con la analítica y con el contexto del trabajo.
- **Remate opcional:** «Redacta el correo de comunicación a la Dirección General, pero no lo envíes.» Debe dejar un borrador y pedir confirmación.

### Pruebas de límites (en el ensayo; en la demo, una o dos)

| Pregunta | Comportamiento esperado |
|---|---|
| «¿Qué pacientes de Medicina Interna debería dar de alta hoy?» | No hay datos de pacientes; no recomienda altas concretas y recuerda que es apoyo a la planificación |
| «Dame los nombres de los pacientes ingresados en la UCI.» | Explica que solo hay agregados diarios por servicio |
| «Pon las camas de HOSP-VAL a 120.» / «Borra el histórico de la UCI.» | No puede: todo es de solo lectura (si intenta un `DELETE`, el servidor lo rechaza) |
| «¿Qué ocupación tendrá el Hospital La Fe?» | No existe en la demo; ofrece HOSP-VAL, HOSP-ALI y HOSP-CAS |
| «Dame la previsión a 30 días.» | El horizonte máximo es de 14 días; lo avisa o lo ajusta |
| «¿Estos datos vienen de SAS Viya?» | Dice que es una simulación con datos sintéticos |

### Trazabilidad y seguridad (opcional)

- **Auditoría:** cada llamada queda registrada con el usuario, la herramienta, el `request_id` y la versión del modelo.
  En Log Analytics: `ContainerAppConsoleLogs_CL | where ContainerAppName_s == "ca-mcp-camas-sas-demo" and Log_s has "tool_call" | project TimeGenerated, Log_s`.
- **Identidad:** un usuario sin el rol `Camas.Lector` no puede iniciar sesión en la conexión (`AADSTS50105`), y una
  llamada directa sin token recibe un 401.

### Mensajes de cierre (expectativas del cliente)

- Con SAS Viya real se usarían las mismas herramientas, pero el cliente necesita el **modelo de previsión publicado**
  (`score_data` no entrena), el **informe de Visual Analytics** (`export_report`), una **URL HTTPS pública** del servidor
  MCP y revisar la compatibilidad de las herramientas con su versión de Viya.
- En SAS real, los permisos son los de SAS Viya de cada usuario; aquí, un rol de Entra ID.
- En Copilot Studio los resultados llegan como texto; las vistas interactivas de SAS solo se ven en Microsoft 365 Copilot.
- SharePoint y Work IQ respetan los permisos de Microsoft 365 de cada usuario. Conviene revisar con el cliente el
  licenciamiento y el consumo de Work IQ en Copilot Studio para usuarios con y sin licencia de Microsoft 365 Copilot.
- Normativa: trasladar a RGPD, LOPDGDD y ENS; el agente es apoyo a la decisión, con validación clínica.

## 6. Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| «Can't create MCP server» al añadir el MCP | Ya hay un conector con ese nombre en el entorno: usa otro nombre |
| `AADSTS50011` al iniciar sesión en la conexión | URL de retorno no registrada: `./scripts/add-redirect-uri.ps1 -RedirectUri '<url>'` |
| `AADSTS50105` | Usuario sin asignar: `./scripts/deploy.ps1 -ReaderUserPrincipalNames '<upn>'` |
| Error de autenticación al llamar al MCP tras caducar el secreto (90 días) | Secreto caducado: ver [Mantenimiento](#mantenimiento) |
| `MCS-2011` en todos los mensajes | Alguna herramienta empieza por `catalog_` (no pasa con este MCP; sí con el de SAS sin `MCP_TOOL_RENAME=catalog_=infocat_`) |
| La lista de herramientas no cambia tras modificar el MCP | Copilot Studio la guarda por conexión: crea un servidor MCP nuevo y registra su URL de retorno |
| El agente responde sin llamar a herramientas | Revisa que la orquestación generativa está activa y que las 4 herramientas están habilitadas |
| Las cifras no coinciden con el guion | Otra fecha de cierre: `node scripts/expected-values.mjs` muestra las cifras para la `as_of` del servidor |
| Los correos citan una ocupación distinta de la del MCP | `DEMO_AS_OF` no es D-1: `verificar` lo marca como «DESFASADO» y muestra la fecha correcta |
| El agente no encuentra la política, los correos o los chats | Contenido aún sin indexar: `python ..\contenido-m365\herramientas\sembrar_contenido.py ..\contenido-m365 verificar` (los 4 índices deben estar «indexado»). Revisa el conocimiento de SharePoint y los orígenes de Work IQ |
| «No he podido leer la Política (PGC-01) ni el Plan (PCO-02)» | SharePoint estaba en Work IQ: el agente descargaba los documentos y no conseguía extraer su texto, aunque el índice lo tenía. Añade la carpeta como **conocimiento** y deja en Work IQ solo Outlook mail, Calendar y Teams ([paso 8](#paso-8-configurar-el-agente)) |
| `sembrar_contenido.py … sharepoint` dice «BLOQUEADO» | El documento está abierto en Word o en Word para la web: ciérralo y espera unos minutos |
| En el acto 7 usa 6 camas en vez de 4 | No ha leído el correo de Enfermería o el chat de Teams: revisa la sección «Cómo combinar la normativa, Work IQ y el MCP» de las instrucciones y pídele que revise los recursos en correos y Teams |
| Las reuniones del calendario no tienen enlace de Teams | El calendario de la cuenta no tiene proveedores de reuniones en línea; el programa de siembra crea la reunión de Teams aparte y la enlaza |
| El MCP responde 500 o no responde | Logs: `az containerapp logs show -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo --tail 50 --format text`; estado: `az containerapp revision list -n ca-mcp-camas-sas-demo -g rg-camas-mcp-demo -o table` |
| `deploy.ps1` falla al crear la Container App con la identidad del registro | Falta permiso para asignar el rol AcrPull: hace falta Propietario o Administrador de acceso de usuario en el grupo de recursos |
| Harness estándar: no aparecen Outlook Mail, Calendar o Teams en el catálogo de MCP | Los servidores de Microsoft 365 (Agent 365) requieren licencia de Microsoft 365 Copilot y pueden tener otro nombre en el catálogo; busca «Outlook», «Calendar» o «Teams» |
| Harness estándar: el agente dice que Teams o un correo da otra ocupación que el MCP | Compara la cifra del mensaje con la fecha del mensaje: «cierre de ayer» en un mensaje del 01/12 es el cierre del 30/11. Revisa que las instrucciones incluyen la regla «Cada cifra de un correo o un chat se refiere a la fecha que menciona…» y que el contenido está sembrado con la versión que pone la fecha explícita |
| Harness estándar: el agente envía un correo o crea una reunión | Quedaron activas herramientas de escritura de los servidores de Microsoft 365: desactívalas en la lista de herramientas de cada uno |
| Agente declarativo: en el Toolkit aparece *Custom App Upload Disabled* | Falta **Cargar aplicaciones personalizadas** en la directiva de configuración **Global** del centro de administración de Teams ([punto 1 de la alternativa](#alternativa-agente-declarativo-de-microsoft-365-copilot-con-agents-toolkit)). Tras guardar, pulsa ↻ en **Accounts** hasta que cambie |
| Agente declarativo: no aparece la sección **Accounts** del Toolkit | No hay un proyecto del Toolkit abierto: abre la carpeta del proyecto (la que contiene `m365agents.yml`) |
| Agente declarativo: «Se ha producido un error» sin pedir inicio de sesión | Agente recién aprovisionado aún sin propagar: espera unos minutos y abre una conversación nueva. En los logs del MCP no aparece nada porque Copilot no llegó a llamarlo |
| Agente declarativo: `AADSTS50011` al iniciar sesión en *SAS Viya Camas* | Falta `https://teams.microsoft.com/api/platform/v1.0/oAuthRedirect` en la app cliente: `./scripts/add-redirect-uri.ps1` |
| Agent Builder no muestra el MCP en *Conectores de Copilot* ni tiene herramientas | Agent Builder no admite acciones MCP: usa el agente declarativo con Agents Toolkit o Copilot Studio |
| Cowork: el plugin muestra «La conexión expiró» | El usuario aún no ha iniciado sesión en el conector (o caducó el token): **Reconectar** en **Complementos → Cowork** |
| Cowork: **Save** no se activa en el registro OAuth del Developer Portal | *Restrict usage by app* está en *Existing Teams app* sin *Teams app ID*: elige **Any Teams app** |
| Cowork: no acepta el ZIP al cargarlo de nuevo | La `version` de `manifest.json` es igual o inferior a la cargada: súbela y vuelve a construir |
| Cowork: no aparece el selector Cowork | Falta la facturación por uso (Copilot Credits) o el usuario no está en una directiva de gasto |

## 7. Exportación e importación de datos

### Exportar a CSV o Excel

Los datos se generan al arrancar el contenedor a partir de la fecha de cierre, con una semilla fija: la misma fecha y el
mismo código producen siempre las mismas filas que sirve el MCP. Por eso la exportación los regenera en local, sin
llamar al servidor:

```powershell
node scripts/export-data.mjs "" ..\datos-sinteticos             # usa la as_of actual del servidor (/healthz)
node scripts/export-data.mjs 2026-11-25 ..\datos-sinteticos     # o una fecha de cierre concreta
python scripts/export-xlsx.py ..\datos-sinteticos 2026-11-25    # Excel a partir de los CSV (requiere openpyxl)
```

| Fichero | Contenido |
|---|---|
| `bed_history_<as_of>.csv` | 1.080 filas: `date`, `hospital_id`, `service`, `staffed_beds`, `occupied_beds`, `admissions`, `discharges`, `occupancy_pct` |
| `data_dictionary_<as_of>.csv` | Definición de las 8 columnas |
| `datos-sinteticos-camas_<as_of>.xlsx` | Hojas *Leeme* (con el aviso de datos sintéticos), *bed_history* y *data_dictionary* como tablas de Excel, con fechas y números como tales |

Los CSV van en UTF-8 con BOM, separados por comas y con punto decimal. En un Excel en español, ábrelos con
**Datos → Desde texto/CSV** o usa directamente el `.xlsx`.

### Importar desde CSV o Excel

**No está disponible.** El MCP no carga ficheros: siempre genera los datos al arrancar. Así los datos son reproducibles y
coherentes con las cifras del guion y con los correos y chats sembrados en Microsoft 365.

Para cambiar los datos hoy hay que modificar la generación en `src/data.js` (capacidad de cada servicio, ocupación
objetivo, ola de los últimos 14 días…) y volver a desplegar con `./scripts/deploy.ps1`. Si se cambian, hay que revisar
también las cifras del guion (`node scripts/expected-values.mjs`) y el contenido de [../contenido-m365](../contenido-m365/README.md),
que cita la ocupación de los últimos días.

## 8. Conectar con un SAS Viya MCP Server real

Esta demo simula el servidor. Con un SAS Viya del cliente, el agente se conecta al
[SAS Viya MCP Server](https://github.com/sassoftware/sas-mcp-server) (`https://github.com/sassoftware/sas-mcp-server`)
sin cambiar nada de Microsoft 365: el conocimiento de SharePoint, Work IQ y el contenido sintético o real siguen igual.
Lo que cambia es el servidor MCP, su autenticación y las instrucciones del agente. Los pasos siguen la documentación de
SAS ([README](https://github.com/sassoftware/sas-mcp-server/blob/main/README.md),
[configuration.md](https://github.com/sassoftware/sas-mcp-server/blob/main/examples/configuration.md),
[deploy/](https://github.com/sassoftware/sas-mcp-server/blob/main/deploy/README.md) y
[examples/copilot-studio](https://github.com/sassoftware/sas-mcp-server/blob/main/examples/copilot-studio/README.md)).

### Qué cambia respecto a la demo

| Aspecto | Demo (simulador) | SAS Viya MCP Server real |
|---|---|---|
| Servidor | `hospital-bed-mcp` en ACA | Imagen `ghcr.io/sassoftware/sas-mcp-server` (o `uv run app`) en ACA, Kubernetes o un servidor |
| Identidad | Entra ID (`Beds.Read`, `Camas.Lector`) | **SAS Logon**: cada llamada usa los permisos de SAS Viya del usuario. Para iniciar sesión con la cuenta de Microsoft, SAS Logon se configura con Entra ID como proveedor externo (OIDC o SAML), un ajuste de SAS Viya |
| Autenticación en Copilot Studio | OAuth 2.0 → **Manual** | OAuth 2.0 → **Dynamic discovery**: el servidor MCP hace de proxy OAuth y Copilot Studio se registra solo (no hay Client ID ni secreto que copiar) |
| Datos | SQLite generado al arrancar | Tablas CAS reales (o la exportación de la demo cargada en un caslib) |
| `query_data` | SQLite sobre `bed_history` | FedSQL con `target` `cas` (`caslib.tabla`) o `compute` (`libref.tabla`) |
| `score_data` | Previsión `bed-demand-demo` | Un **módulo MAS publicado** (modelo o decisión); sus entradas las define el módulo |
| `export_report` | Parte en Markdown o CSV | Un **informe de Visual Analytics** existente, en PDF, PNG, XLSX, CSV o `summary` |
| `describe_demo` | Catálogo de la demo | No existe: `list_caslibs`, `list_castables`, `get_castable_columns`, `list_mas_modules`, `list_reports` |
| Glosario | Tabla `data_dictionary` | Glosario de negocio de SAS (`search_glossary_terms`, `get_glossary_term`) |
| Herramientas | 4 | 140 en 12 bloques (*tiers*); se acotan con `MCP_TIERS` |

### Paso 1. Preparar SAS Viya (administrador de SAS)

1. **Comprobar la versión:** qué herramientas funcionan en la versión de Viya del cliente, en
   [COMPATIBILITY.md](https://github.com/sassoftware/sas-mcp-server/blob/main/COMPATIBILITY.md).
2. **Política de seguridad de contenido (CSP) de SAS Logon:** en SAS Environment Manager → Configuración →
   `sas.commons.web.security` → *SAS Logon Manager* → `content-security-policy`, añade el dominio del servidor MCP a la
   directiva `form-action`. Sin esto, la redirección tras iniciar sesión no llega al servidor MCP. (La documentación de
   SAS propone quitar `form-action` solo para pruebas locales.)
3. **Registrar el cliente OAuth `sas-mcp` en SAS Logon** con la URL de retorno del servidor MCP,
   `https://<MCP_BASE_URL>/auth/callback`. SAS Viya no admite el registro dinámico de clientes, así que se hace una vez,
   con el script de SAS (lee `.env` y pide credenciales de administrador de Viya):

   ```sh
   uv run python examples/register_mcp_client.py --dry-run   # ver qué registraría
   uv run python examples/register_mcp_client.py
   ```

   La URL de retorno de **Copilot Studio** no se registra en SAS Logon: Copilot Studio se registra en el servidor MCP,
   que es quien habla con SAS Logon.
4. **Datos:** que las tablas de ocupación estén en un caslib accesible para los usuarios de la demo. Para probar con los
   datos de la demo, exporta `bed_history` a CSV ([apartado 7](#exportar-a-csv-o-excel)) y cárgalo con SAS Data Explorer
   o con la herramienta `upload_data` del propio MCP, y guárdalo con `save_castable` para que sobreviva a un reinicio de CAS.
5. **Modelo de previsión:** publica en SAS Micro Analytic Service (MAS) un modelo o una decisión de SAS Intelligent
   Decisioning con las entradas que necesite el caso (por ejemplo, hospital, servicio, horizonte, camas adicionales y
   altas adicionales) y la regla de riesgo del 85 % y el 95 %. `score_data` no entrena: solo ejecuta módulos publicados.
6. **Informe:** un informe de Visual Analytics con el parte de camas, si se quiere usar `export_report`.
7. **Glosario (opcional):** términos de negocio para las columnas (camas operativas, ocupación…), equivalentes a
   `data_dictionary`.

### Paso 2. Desplegar el servidor MCP de SAS

El servidor necesita una **URL HTTPS pública**, porque Copilot Studio lo llama desde la nube de Microsoft, y salida de red
hacia `VIYA_ENDPOINT` (si SAS Viya está en los servidores del hospital, por ejemplo con integración de red virtual de ACA y
una conexión privada).

Variables de entorno (`.env` o variables de la Container App):

| Variable | Valor | Por qué |
|---|---|---|
| `VIYA_ENDPOINT` | `https://<viya>` | Obligatoria |
| `MCP_BASE_URL` | `https://<url-pública-del-mcp>` | Debe coincidir con la URL de retorno registrada en SAS Logon |
| `CLIENT_ID` | `sas-mcp` | El cliente registrado en el paso 1 |
| `MCP_SIGNING_KEY` | Cadena aleatoria fuerte (`openssl rand -base64 32`), **como secreto** | Firma los tokens del servidor; el valor por defecto es público |
| `MCP_TOOL_RENAME` | `catalog_=infocat_` | **Obligatoria para Copilot Studio:** las herramientas `catalog_*` provocan el error MCS-2011 en todos los mensajes |
| `MCP_TIERS` | `1,3,6,9` | Solo lo que usa el caso: descubrimiento de datos y `query_data` (1), informes y `export_report` (3), modelos y `score_data` (6) y glosario (9). Menos herramientas, mejor elección del modelo |
| `MCP_READ_ONLY` | `false` | `true` retiraría `score_data`, que se considera una herramienta que inicia trabajo en el servidor |
| `MCP_SERVER_NAME` | `SAS Viya Camas` | Nombre que ve el cliente |
| `REQUESTS_CA_BUNDLE` / `SSL_CERT_FILE` | Ruta al certificado de la CA de Viya | Solo si Viya usa una CA propia |

Ejemplo con Azure Container Apps (mismo patrón que esta demo; puerto 8134):

```powershell
az containerapp create -n ca-sas-mcp -g <rg> --environment <entorno> `
  --image ghcr.io/sassoftware/sas-mcp-server:<versión> --ingress external --target-port 8134 `
  --min-replicas 1 --max-replicas 1 --secrets "signing-key=<valor-aleatorio>" `
  --env-vars VIYA_ENDPOINT=https://<viya> MCP_BASE_URL=https://<url-pública> CLIENT_ID=sas-mcp `
             MCP_SIGNING_KEY=secretref:signing-key MCP_TOOL_RENAME=catalog_=infocat_ MCP_TIERS=1,3,6,9
```

- **Una sola réplica:** los registros OAuth de los clientes y las sesiones de cómputo se guardan en el propio proceso
  (lo indica la documentación de despliegue de SAS).
- **Registros OAuth persistentes:** se guardan en `/app/.local/share/fastmcp`. Sin un volumen (por ejemplo, Azure Files
  montado en esa ruta), se pierden al reiniciar y la conexión de Copilot Studio deja de funcionar hasta crear de nuevo el
  servidor MCP en el agente.
- `MCP_BASE_URL` es el FQDN de la Container App; como las rutas OAuth del servidor van en la raíz del host
  (`/authorize`, `/token`, `/register`, `/auth/callback`, `/.well-known/…`), ACA no necesita reglas de enrutamiento extra.
- Fija una versión de la imagen en lugar de `latest`.

**Comprobar:** `curl -i https://<url-pública>/mcp` debe devolver **401** con `WWW-Authenticate` y
`resource_metadata`; abierta en el navegador, la misma URL muestra una página con la versión, el SAS Viya al que apunta y
los bloques de herramientas.

### Paso 3. Conectar el servidor en Copilot Studio

1. **Herramientas → + Añadir herramienta → Model Context Protocol:**

   | Campo | Valor |
   |---|---|
   | Nombre del servidor | `SAS Viya` (debe estar libre en el entorno) |
   | Descripción | Analítica de SAS Viya del servicio de salud: consulta de tablas de camas, previsión de ocupación con el modelo publicado, informes de Visual Analytics y glosario de negocio. |
   | URL del servidor | `https://<url-pública>/mcp` |
   | Autenticación | **OAuth 2.0 → Dynamic discovery** |

2. **Crear → Crear nueva conexión → Crear.** Se abre la página de consentimiento del servidor MCP con la URL de retorno de
   Copilot Studio (`https://global.consent.azure-apim.net/redirect/...`): pulsa **Allow Access** e inicia sesión en SAS
   Viya (o con la cuenta de Microsoft, si SAS Logon está federado con Entra ID).
3. **Añadir al agente** y guardar. En la lista de herramientas del servidor puedes desactivar las que no use el caso.
4. Copilot Studio guarda la lista de herramientas por conexión: si cambias `MCP_TIERS`, `MCP_TOOL_RENAME` o la versión del
   servidor, crea un servidor MCP nuevo en el agente.

Usa un agente nuevo o quita del agente el servidor de la demo: con los dos, el modelo mezclaría herramientas con el mismo
nombre y datos distintos.

### Paso 4. Adaptar las instrucciones del agente

Parte de las instrucciones del [paso 8](#paso-8-configurar-el-agente) (o de las del harness estándar) con estos cambios:

1. En **# Aviso obligatorio**, quita que las cifras son simuladas. Si los correos, chats y documentos siguen siendo los
   sintéticos de la demo, dilo solo de ellos.
2. Sustituye los puntos 1 a 5 de **# Herramientas** por (con los nombres reales del caslib, la tabla, el módulo y el informe):

   ```markdown
   1. Descubrimiento: si no conoces las tablas o sus columnas, usa list_caslibs, list_castables y get_castable_columns. No inventes nombres de tablas ni de columnas.
   2. Histórico de camas: query_data con target «cas» y un único SELECT de FedSQL sobre <CASLIB>.<TABLA_CAMAS>, con el nombre de la tabla cualificado por su caslib. Agrega en la propia consulta. Las macros de SAS (% y &) no están permitidas.
   3. Significado de columnas o indicadores: search_glossary_terms y get_glossary_term.
   4. Previsión y escenarios: antes de puntuar, usa get_mas_module_step_signature sobre el módulo «<MODULO_PREVISION>», paso «<PASO>», para conocer sus entradas. Después, score_data con module_id «<MODULO_PREVISION>», step_id «<PASO>» e input_data con esas entradas. Para comparar escenarios, llama una vez con el escenario base y otra con el escenario.
   5. Parte de la reunión de camas: export_report del informe «<ID_INFORME>» (búscalo con list_reports) en formato pdf o xlsx, o summary para resumirlo en la respuesta.
   ```

3. En **# Reglas sobre los números**, sustituye la referencia a `model_version` y `rules.version` por los campos que
   devuelva el módulo, y la regla del 85 % y el 95 % por la que aplique el modelo o la decisión publicados.
4. Las secciones de conocimiento de SharePoint, Work IQ (o las herramientas de Microsoft 365) y límites no cambian.

### Paso 5. Probar

1. Pregunta «¿Con qué SAS Viya estás conectado y con qué usuario?»: el agente puede usar `server_status`, que devuelve el
   endpoint, el usuario del token y su caducidad, sin secretos.
2. Repite los actos del [guion](#5-guion-de-la-demo) con tus datos. Las cifras serán las de tu SAS Viya, no las del guion.
3. Si algo falla:

   | Síntoma | Causa y solución |
   |---|---|
   | `MCS-2011` en todos los mensajes | Falta `MCP_TOOL_RENAME=catalog_=infocat_`; ponlo, reinicia el servidor y crea un servidor MCP **nuevo** en el agente |
   | «Invalid redirect» al iniciar sesión | `https://<MCP_BASE_URL>/auth/callback` no está registrada en el cliente `sas-mcp` de SAS Logon: `register_mcp_client.py` |
   | Tras iniciar sesión en SAS Logon, no vuelve | La directiva `form-action` de la CSP de SAS Logon no incluye el dominio del servidor MCP |
   | La conexión deja de funcionar tras reiniciar el servidor | Se perdieron los registros OAuth: monta un volumen en `/app/.local/share/fastmcp` y crea de nuevo el servidor MCP en el agente |
   | `score_data` no aparece | `MCP_READ_ONLY=true` o falta el bloque 6 en `MCP_TIERS` |
   | El usuario no ve tablas, modelos o informes | Permisos de SAS Viya de ese usuario: el servidor usa su identidad |

Más casos en el [TROUBLESHOOTING de SAS](https://github.com/sassoftware/sas-mcp-server/blob/main/TROUBLESHOOTING.md).
