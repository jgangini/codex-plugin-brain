$ErrorActionPreference = 'Stop'
Push-Location "$PSScriptRoot/.."
try {
    sentrux gate --save .
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    if (Test-Path '.sentrux/rules.toml') { sentrux check .; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
} finally { Pop-Location }
