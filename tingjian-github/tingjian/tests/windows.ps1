# Windows native self-test in an isolated account directory. Never uses the real notes path.
$ErrorActionPreference = 'Stop'
$SkillRoot = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $HOME '.codex\skill-runtimes\tingjian-v3\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Py)) {
    & py -3 -I (Join-Path $SkillRoot 'scripts\setup.py')
    if ($LASTEXITCODE -ne 0) { throw 'Setup failed' }
}
foreach ($Test in 'test_memory.py','test_dialog.py') {
    & $Py -IB (Join-Path $PSScriptRoot $Test)
    if ($LASTEXITCODE -ne 0) { throw "Failed $Test" }
}
Write-Output 'Memory and UI tests passed.'
