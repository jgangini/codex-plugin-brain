param(
    [Parameter(Mandatory)] [uri] $Endpoint,
    [ValidatePattern('^[a-z][a-z0-9-]{0,29}$')] [string] $Name = 'brain',
    [switch] $OpenCodex
)

$ErrorActionPreference = 'Stop'
$loopback = $Endpoint.Host -in @('localhost', '127.0.0.1', '[::1]')
if (!$Endpoint.IsAbsoluteUri -or $Endpoint.UserInfo -or $Endpoint.Query -or $Endpoint.Fragment -or
    $Endpoint.AbsolutePath -ne '/mcp' -or ($Endpoint.Scheme -ne 'https' -and !($loopback -and $Endpoint.Scheme -eq 'http'))) {
    throw 'Use an HTTPS MCP endpoint, or an HTTP loopback endpoint, ending in /mcp.'
}

$codex = Get-Command codex -CommandType Application -ErrorAction Stop
$envName = 'BRAIN_TOKEN_' + $Name.ToUpperInvariant().Replace('-', '_')
$connections = & $codex.Source mcp list --json
if ($LASTEXITCODE) { throw 'Codex could not read its MCP connections.' }
$existing = $connections | ConvertFrom-Json | Where-Object { $_.name -eq $Name }
if ($existing -and ($existing.transport.url -ne $Endpoint.AbsoluteUri -or
    $existing.transport.bearer_token_env_var -ne $envName)) {
    throw 'That name is already in use. Choose another connection name with -Name.'
}
$token = Read-Host 'Brain access token' -AsSecureString
try {
    $plainToken = [System.Net.NetworkCredential]::new('', $token).Password
    if ($plainToken.Length -lt 32 -or $plainToken.Length -gt 128 -or $plainToken -notmatch '^[A-Za-z0-9_-]+$') {
        throw 'Enter a Brain token issued by the library owner.'
    }
    [Environment]::SetEnvironmentVariable($envName, $plainToken, 'Process')
    $plainToken = $null
    if (!$existing) {
        & $codex.Source mcp add $Name --url $Endpoint.AbsoluteUri --bearer-token-env-var $envName
        if ($LASTEXITCODE) { throw 'Codex could not register this MCP connection.' }
    }
    if (!$OpenCodex) {
        Write-Host 'Connection added. Use -OpenCodex to start a local session that can read this token.'
        return
    }
    & $codex.Source
} finally {
    [Environment]::SetEnvironmentVariable($envName, $null, 'Process')
    $token.Dispose()
}
