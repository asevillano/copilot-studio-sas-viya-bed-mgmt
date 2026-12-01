#Requires -Version 7
<#
  Despliega la demo del MCP sintetico de camas hospitalarias:
  - Entra ID: aplicacion API (scope Beds.Read, rol Camas.Lector, tokens v2) y cliente confidencial para Copilot Studio.
  - Azure: ACR (build en la nube), entorno y Container App con identidad gestionada para AcrPull.
  Idempotente: reutiliza lo que ya existe. El secreto del cliente se guarda fuera del repositorio.

  Precedencia de cada valor: parametro > config.local.json (raiz del repositorio, no se publica) > valor por defecto.
  Sin suscripcion indicada, usa la suscripcion activa de Azure CLI.
#>
param(
  [string]$SubscriptionId,
  [string]$ResourceGroup,
  [string]$Location,
  [string]$EnvironmentName,
  [string]$AppName,
  [string]$ApiAppDisplayName,
  [string]$ClientAppDisplayName,
  [string]$AcrPrefix,
  [string[]]$ReaderUserPrincipalNames = @(),
  [string]$SecretOutFile = (Join-Path $HOME '.hospital-bed-mcp\copilot-studio-oauth.json'),
  [int]$SecretLifetimeDays = 90,
  [string]$ConfigFile = (Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'config.local.json')
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path $PSScriptRoot -Parent

$defaults = [ordered]@{
  SubscriptionId = $null; ResourceGroup = 'rg-camas-mcp-demo'; Location = 'spaincentral'
  EnvironmentName = 'cae-camas-mcp-demo'; AppName = 'ca-mcp-camas-sas-demo'
  ApiAppDisplayName = 'Camas MCP Demo API'; ClientAppDisplayName = 'Camas MCP Demo - Copilot Studio'; AcrPrefix = 'acrcamas'
}
$local = if (Test-Path $ConfigFile) { (Get-Content $ConfigFile -Raw | ConvertFrom-Json).azure } else { $null }
foreach ($name in $defaults.Keys) {
  if (-not (Get-Variable $name -ValueOnly)) {
    $fromLocal = if ($local) { $local.($name.Substring(0, 1).ToLower() + $name.Substring(1)) } else { $null }
    Set-Variable $name ($fromLocal ?? $defaults[$name])
  }
}
if (-not $ReaderUserPrincipalNames -and $local.readerUserPrincipalNames) { $ReaderUserPrincipalNames = @($local.readerUserPrincipalNames) }
if ($AcrPrefix -notmatch '^[a-z0-9]{3,40}$') { throw 'AcrPrefix solo admite minusculas y numeros (3-40).' }
if (Test-Path $ConfigFile) { Write-Host "Configuracion local: $ConfigFile" }

function Invoke-Az {
  $output = & az @args
  if ($LASTEXITCODE -ne 0) { throw "Fallo: az $($args -join ' ')" }
  $output
}

function Invoke-Graph([string]$Method, [string]$Path, $Body) {
  $azArgs = @('rest', '--method', $Method, '--url', "https://graph.microsoft.com/v1.0$Path")
  $file = $null
  if ($null -ne $Body) {
    $file = New-TemporaryFile
    [IO.File]::WriteAllText($file, ($Body | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))
    $azArgs += @('--body', "@$file", '--headers', 'Content-Type=application/json')
  }
  try {
    $output = & az @azArgs
    if ($LASTEXITCODE -ne 0) { throw "Fallo Graph: $Method $Path" }
  } finally { if ($file) { Remove-Item $file } }
  if ($output) { ($output -join "`n") | ConvertFrom-Json }
}

function Get-App([string]$DisplayName) {
  $filter = [uri]::EscapeDataString("displayName eq '$DisplayName'")
  $apps = (Invoke-Graph GET "/applications?`$filter=$filter").value
  if ($apps.Count -gt 1) { throw "Hay varias aplicaciones llamadas '$DisplayName'." }
  $apps | Select-Object -First 1
}

function Get-ServicePrincipal([string]$AppId) {
  $sp = (Invoke-Graph GET "/servicePrincipals?`$filter=appId eq '$AppId'").value | Select-Object -First 1
  if (-not $sp) { $sp = Invoke-Graph POST '/servicePrincipals' @{ appId = $AppId } }
  $sp
}

if ($SubscriptionId) { Invoke-Az account set --subscription $SubscriptionId | Out-Null }
$SubscriptionId = Invoke-Az account show --query id -o tsv
$tenantId = Invoke-Az account show --query tenantId -o tsv
$me = Invoke-Graph GET '/me?$select=id,userPrincipalName'
Write-Host "Tenant $tenantId, usuario $($me.userPrincipalName)"

# --- Entra: aplicacion API ---------------------------------------------------
$api = Get-App $ApiAppDisplayName
if (-not $api) {
  Write-Host 'Creando aplicacion API...'
  $api = Invoke-Graph POST '/applications' @{
    displayName = $ApiAppDisplayName
    signInAudience = 'AzureADMyOrg'
    api = @{
      requestedAccessTokenVersion = 2
      oauth2PermissionScopes = @(@{
        id = [guid]::NewGuid().ToString(); value = 'Beds.Read'; type = 'User'; isEnabled = $true
        adminConsentDisplayName = 'Consultar la demo sintetica de camas'
        adminConsentDescription = 'Permite al agente consultar datos sinteticos de camas en nombre del usuario.'
        userConsentDisplayName = 'Consultar la demo sintetica de camas'
        userConsentDescription = 'Permite al agente consultar datos sinteticos de camas en su nombre.'
      })
    }
    appRoles = @(@{
      id = [guid]::NewGuid().ToString(); value = 'Camas.Lector'; allowedMemberTypes = @('User'); isEnabled = $true
      displayName = 'Lector de camas (demo)'; description = 'Puede usar las herramientas de lectura del MCP sintetico de camas.'
    })
  }
}
if ($api.identifierUris -notcontains "api://$($api.appId)") {
  Invoke-Graph PATCH "/applications/$($api.id)" @{ identifierUris = @("api://$($api.appId)") } | Out-Null
}
$api = Invoke-Graph GET "/applications/$($api.id)"
if ($api.api.requestedAccessTokenVersion -ne 2) { throw 'La API debe emitir tokens v2.' }
$scopeId = ($api.api.oauth2PermissionScopes | Where-Object value -eq 'Beds.Read').id
$roleId = ($api.appRoles | Where-Object value -eq 'Camas.Lector').id
$apiSp = Get-ServicePrincipal $api.appId

# --- Entra: cliente confidencial para Copilot Studio --------------------------
$graphSp = (Invoke-Graph GET "/servicePrincipals?`$filter=appId eq '00000003-0000-0000-c000-000000000000'").value[0]
$openIdId = ($graphSp.oauth2PermissionScopes | Where-Object value -eq 'openid').id
$offlineId = ($graphSp.oauth2PermissionScopes | Where-Object value -eq 'offline_access').id
$client = Get-App $ClientAppDisplayName
if (-not $client) {
  Write-Host 'Creando aplicacion cliente para Copilot Studio...'
  $client = Invoke-Graph POST '/applications' @{
    displayName = $ClientAppDisplayName
    signInAudience = 'AzureADMyOrg'
    web = @{ redirectUris = @() }
    requiredResourceAccess = @(
      @{ resourceAppId = $api.appId; resourceAccess = @(@{ id = $scopeId; type = 'Scope' }) },
      @{ resourceAppId = '00000003-0000-0000-c000-000000000000'; resourceAccess = @(
        @{ id = $openIdId; type = 'Scope' }, @{ id = $offlineId; type = 'Scope' }) }
    )
  }
}
$clientSp = Get-ServicePrincipal $client.appId

# Consentimiento de administrador para que el usuario no vea avisos de consentimiento.
foreach ($grant in @(@{ resource = $apiSp.id; scope = 'Beds.Read' }, @{ resource = $graphSp.id; scope = 'openid offline_access' })) {
  $existing = (Invoke-Graph GET "/oauth2PermissionGrants?`$filter=clientId eq '$($clientSp.id)' and resourceId eq '$($grant.resource)'").value
  if (-not $existing) {
    Invoke-Graph POST '/oauth2PermissionGrants' @{ clientId = $clientSp.id; consentType = 'AllPrincipals'; resourceId = $grant.resource; scope = $grant.scope } | Out-Null
  }
}

# Solo usuarios asignados pueden iniciar sesion en el cliente y reciben el rol en el token de la API.
Invoke-Graph PATCH "/servicePrincipals/$($clientSp.id)" @{ appRoleAssignmentRequired = $true } | Out-Null
$readers = @($me.id) + @($ReaderUserPrincipalNames | ForEach-Object { (Invoke-Graph GET "/users/$([uri]::EscapeDataString($_))?`$select=id").id })
foreach ($principalId in ($readers | Select-Object -Unique)) {
  foreach ($target in @(@{ sp = $apiSp.id; role = $roleId }, @{ sp = $clientSp.id; role = '00000000-0000-0000-0000-000000000000' })) {
    $assigned = (Invoke-Graph GET "/servicePrincipals/$($target.sp)/appRoleAssignedTo").value |
      Where-Object { $_.principalId -eq $principalId -and $_.appRoleId -eq $target.role }
    if (-not $assigned) {
      Invoke-Graph POST "/servicePrincipals/$($target.sp)/appRoleAssignedTo" @{ principalId = $principalId; resourceId = $target.sp; appRoleId = $target.role } | Out-Null
    }
  }
}

if (-not (Test-Path $SecretOutFile)) {
  Write-Host 'Generando secreto del cliente...'
  $secret = Invoke-Graph POST "/applications/$($client.id)/addPassword" @{
    passwordCredential = @{ displayName = 'copilot-studio-mcp'; endDateTime = (Get-Date).ToUniversalTime().AddDays($SecretLifetimeDays).ToString('o') }
  }
  New-Item -ItemType Directory -Force (Split-Path $SecretOutFile) | Out-Null
  [ordered]@{
    client_id = $client.appId
    client_secret = $secret.secretText
    secret_expires = $secret.endDateTime
    authorization_url = "https://login.microsoftonline.com/$tenantId/oauth2/v2.0/authorize"
    token_url = "https://login.microsoftonline.com/$tenantId/oauth2/v2.0/token"
    refresh_url = "https://login.microsoftonline.com/$tenantId/oauth2/v2.0/token"
    scopes = "api://$($api.appId)/Beds.Read offline_access"
  } | ConvertTo-Json | Set-Content -Path $SecretOutFile -Encoding utf8NoBOM
  $acl = Get-Acl $SecretOutFile
  $acl.SetAccessRuleProtection($true, $false)
  $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.WindowsIdentity]::GetCurrent().Name, 'FullControl', 'Allow'))
  Set-Acl $SecretOutFile $acl
}

# --- Azure: ACR, build, ACA ---------------------------------------------------
Invoke-Az group create -n $ResourceGroup -l $Location --tags purpose=synthetic-hospital-mcp -o none
$acrName = (Invoke-Az acr list -g $ResourceGroup --query '[0].name' -o tsv)
if (-not $acrName) {
  $acrName = $AcrPrefix + (-join ((48..57) + (97..122) | Get-Random -Count 8 | ForEach-Object { [char]$_ }))
  Write-Host "Creando ACR $acrName..."
  Invoke-Az acr create -n $acrName -g $ResourceGroup -l $Location --sku Basic --admin-enabled false -o none
}
$tag = 'hospital-bed-mcp:' + (Get-Date -Format 'yyyyMMddHHmmss')
Write-Host "Compilando $tag en ACR..."
Invoke-Az acr build -r $acrName -t $tag $ProjectRoot -o none
$image = "$acrName.azurecr.io/$tag"

if (-not (Invoke-Az containerapp env list -g $ResourceGroup --query "[?name=='$EnvironmentName'].name" -o tsv)) {
  Write-Host 'Creando entorno de Container Apps...'
  Invoke-Az containerapp env create -n $EnvironmentName -g $ResourceGroup -l $Location -o none
}
$domain = Invoke-Az containerapp env show -n $EnvironmentName -g $ResourceGroup --query properties.defaultDomain -o tsv
$baseUrl = "https://$AppName.$domain"
$envVars = @("ENTRA_TENANT_ID=$tenantId", "ENTRA_API_CLIENT_ID=$($api.appId)", "PUBLIC_BASE_URL=$baseUrl")

if (Invoke-Az containerapp list -g $ResourceGroup --query "[?name=='$AppName'].name" -o tsv) {
  Write-Host 'Actualizando Container App...'
  Invoke-Az containerapp update -n $AppName -g $ResourceGroup --image $image --set-env-vars @envVars -o none
} else {
  Write-Host 'Creando Container App...'
  # Una replica: los datos sinteticos se generan al arrancar y deben ser identicos en toda la demo.
  Invoke-Az containerapp create -n $AppName -g $ResourceGroup --environment $EnvironmentName --image $image `
    --registry-server "$acrName.azurecr.io" --registry-identity system --ingress external --target-port 8080 `
    --transport http --min-replicas 1 --max-replicas 1 --cpu 0.5 --memory 1.0Gi --env-vars @envVars -o none
}

[ordered]@{
  mcp_url = "$baseUrl/mcp"; health_url = "$baseUrl/healthz"; tenant_id = $tenantId; subscription_id = $SubscriptionId
  api_app_id = $api.appId; client_app_id = $client.appId; client_app_object_id = $client.id
  resource_group = $ResourceGroup; container_app = $AppName; acr = $acrName; image = $image
  oauth_settings_file = $SecretOutFile
} | ConvertTo-Json | Set-Content (Join-Path $ProjectRoot 'deployment.json') -Encoding utf8NoBOM
Write-Host "MCP: $baseUrl/mcp"
Write-Host "Configuracion OAuth para Copilot Studio (contiene secreto): $SecretOutFile"
