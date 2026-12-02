# Copilot Studio + MCP de SAS Viya (simulado): demo de gestión de camas hospitalarias

Demo de un agente de **Microsoft Copilot Studio** que ayuda a la Unidad de Gestión de Camas de un hospital a preparar la
reunión diaria de camas y el Comité de Contingencia. Combina:

- **Analítica de SAS Viya por MCP**, con un servidor MCP propio en **Azure Container Apps** que imita las herramientas
  del SAS Viya MCP Server (`query_data`, `score_data`, `export_report`) con datos sintéticos, protegido con
  **Microsoft Entra ID**. Referencia: [github.com/sassoftware/sas-mcp-server](https://github.com/sassoftware/sas-mcp-server).
- **Normativa del hospital** en **SharePoint**, añadida al agente como conocimiento.
- **Correos, reuniones y chats** de Outlook y Teams con **Work IQ**.

> **Todo es sintético.** Hospitales, personas, correos, documentos y cifras son ficticios. No es SAS ni un modelo validado
> clínicamente, y no es un proyecto oficial de Microsoft ni de SAS. Es apoyo a la planificación, no a la decisión clínica.

## Contenido

| Carpeta | Qué contiene |
|---|---|
| [hospital-bed-mcp/](hospital-bed-mcp/README.md) | Servidor MCP (Node 24), scripts de despliegue en Azure y **README principal**: arquitectura, seguridad, prerrequisitos, despliegue paso a paso del MCP y del agente, guion de la demo, solución de problemas, exportación de datos y cómo conectar con un SAS Viya MCP Server real |
| [contenido-m365/](contenido-m365/README.md) | Contenido sintético de Microsoft 365 (política, plan de contingencia, procedimiento, recursos, correos, reuniones y chats) y el programa que lo siembra en un tenant de demo |
| [config.example.json](config.example.json) | Plantilla de `config.local.json`, con los datos de tu tenant (no se publica) |

## Inicio rápido

1. Copia `config.example.json` como `config.local.json` y rellénalo.
2. Despliega el MCP: `hospital-bed-mcp/scripts/deploy.ps1`.
3. Siembra el contenido de Microsoft 365: `python contenido-m365/herramientas/sembrar_contenido.py contenido-m365 todo --fecha-demo <AAAA-MM-DD>`.
4. Crea y configura el agente en Copilot Studio, o como agente declarativo de Microsoft 365 Copilot con Agents Toolkit.

Los pasos detallados están en el [README principal](hospital-bed-mcp/README.md#4-despliegue-desde-cero) (el agente
declarativo, en la [alternativa con Agents Toolkit](hospital-bed-mcp/README.md#alternativa-agente-declarativo-de-microsoft-365-copilot-con-agents-toolkit)).

## Licencia

[MIT](LICENSE). SAS y SAS Viya son marcas de SAS Institute Inc.; Microsoft, Copilot Studio, SharePoint, Outlook y Teams
son marcas de Microsoft Corporation.
