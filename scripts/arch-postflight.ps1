param([string] $Python = 'python')
$ErrorActionPreference = 'Stop'
Push-Location "$PSScriptRoot/.."
try {
    & $Python -m unittest discover -s tests
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    sentrux gate .
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    if (Test-Path '.sentrux/rules.toml') { sentrux check .; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
} finally { Pop-Location }
