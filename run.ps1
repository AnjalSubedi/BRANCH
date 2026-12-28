$ErrorActionPreference = 'Stop'
$bundled = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
if (Test-Path -LiteralPath $bundled) {
    $python = $bundled
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = 'python'
} else {
    $python = 'py'
}
& $python (Join-Path $PSScriptRoot 'experiment.py') @args
exit $LASTEXITCODE
