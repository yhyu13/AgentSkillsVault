# check-dsh-env.ps1 — read-only environment check for the dsh-delegate skill.
# Prints: dsh binary path + version, DSH_HOME profile list, cli-worker
# presence, and the composed agent-default-model from --dump-config.
# Never boots the profile, never calls a model, never writes config.
# Exit codes: 0 = binary + cli-worker + dump-config all OK; 1 = something missing.

$ErrorActionPreference = 'Continue'
$fail = $false

Write-Output "== dsh binary =="
$cmd = Get-Command dsh.cmd -ErrorAction SilentlyContinue
if (-not $cmd) { $cmd = Get-Command dsh -ErrorAction SilentlyContinue }
if ($cmd) {
    Write-Output ("path:    {0}" -f $cmd.Source)
    $ver = & $cmd.Source --version 2>$null
    Write-Output ("version: {0} (exit {1})" -f ($ver -join ' '), $LASTEXITCODE)
} else {
    Write-Output "FAIL: dsh / dsh.cmd not found on PATH"
    $fail = $true
}

Write-Output ""
Write-Output "== DSH_HOME / profiles =="
$dshHome = $env:DSH_HOME
if (-not $dshHome) { $dshHome = Join-Path $env:USERPROFILE '.dsh' }
Write-Output ("DSH_HOME: {0}" -f $dshHome)
$profilesDir = Join-Path $dshHome 'profiles'
if (Test-Path -LiteralPath $profilesDir) {
    $names = (Get-ChildItem -LiteralPath $profilesDir -Directory | Select-Object -ExpandProperty Name) -join ', '
    Write-Output ("profiles: {0}" -f $names)
    if (Test-Path -LiteralPath (Join-Path $profilesDir 'cli-worker')) {
        Write-Output "cli-worker: present"
    } else {
        Write-Output "FAIL: cli-worker profile not found under $profilesDir"
        $fail = $true
    }
} else {
    Write-Output "FAIL: profiles directory not found: $profilesDir"
    $fail = $true
}

Write-Output ""
Write-Output "== cli-worker composed default model (--dump-config) =="
if ($cmd -and -not $fail) {
    $dump = & $cmd.Source --profile cli-worker --dump-config 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Output "FAIL: --dump-config exited $LASTEXITCODE"
        $fail = $true
    } else {
        # Only the agent-default-model block; drop anything secret-looking.
        $dump | Where-Object { $_ -notmatch '(?i)api[-_]?key|token|secret|password|credential' } |
            Select-String -Pattern 'agent-default-model|^\s+provider:|\s+model:' |
            Select-Object -First 6 | ForEach-Object { Write-Output ("  {0}" -f $_.Line.Trim()) }
        Write-Output ("dump-config lines: {0}" -f $dump.Count)
    }
}

Write-Output ""
if ($fail) {
    Write-Output "RESULT: FAIL - fix the items above or fall back to the main session (see SKILL.md)."
    exit 1
}
Write-Output "RESULT: PASS - dsh + cli-worker are usable for delegation."
exit 0
