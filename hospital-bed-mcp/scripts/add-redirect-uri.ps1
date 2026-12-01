#Requires -Version 7
<#
  Registra en la aplicacion cliente la callback URL que muestra Copilot Studio al crear el servidor MCP
  (OAuth 2.0 > Manual). Ejemplo:
  ./scripts/add-redirect-uri.ps1 -RedirectUri 'https://global.consent.azure-apim.net/redirect/...'
#>
param(
  [Parameter(Mandatory)][string]$RedirectUri,
  [string]$DeploymentFile = (Join-Path (Split-Path $PSScriptRoot -Parent) 'deployment.json')
)
$ErrorActionPreference = 'Stop'
if (([uri]$RedirectUri).Scheme -ne 'https') { throw 'La callback URL debe ser HTTPS.' }
$deployment = Get-Content $DeploymentFile -Raw | ConvertFrom-Json
$app = az rest --method GET --url "https://graph.microsoft.com/v1.0/applications/$($deployment.client_app_object_id)?`$select=web" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'No se pudo leer la aplicacion cliente.' }
$uris = @($app.web.redirectUris) + $RedirectUri | Where-Object { $_ } | Select-Object -Unique
$file = New-TemporaryFile
try {
  [IO.File]::WriteAllText($file, (@{ web = @{ redirectUris = @($uris) } } | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
  az rest --method PATCH --url "https://graph.microsoft.com/v1.0/applications/$($deployment.client_app_object_id)" --body "@$file" --headers 'Content-Type=application/json' | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar la aplicacion cliente.' }
} finally { Remove-Item $file }
Write-Host "Redirect URIs registradas: $($uris -join ', ')"
