# Sync ARIS skills into a Kilo Code project store as REAL directories.
# Kilo's scanner does not follow directory junctions, so copies are required.
# Safety: only directories written by this script are ever removed. A same-named
# REAL directory the user created by hand is skipped with a warning, never deleted.
# A junction/symlink at a skill name is only unlinked (rmdir), because Kilo cannot
# scan it anyway and its contents belong to the target, not to this store.
param(
    [Parameter(Mandatory = $true)][string]$ArisRepo,
    [Parameter(Mandatory = $true)][string]$Project,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$src = Join-Path $ArisRepo 'skills'
if (-not (Test-Path -LiteralPath $src)) { throw "no skills directory under $ArisRepo" }

$dst = Join-Path $Project '.kilo\skills'
$manifest = Join-Path $Project '.kilo\.aris-synced.txt'

if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $dst | Out-Null }

# names this script installed last time (the only directories it may remove)
$owned = @()
if (Test-Path -LiteralPath $manifest) {
    $owned = @(Get-Content -LiteralPath $manifest -Encoding UTF8 |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
}

function Test-ReparseLink($item) {
    if ($null -eq $item) { return $false }
    $isReparse = [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    return (-not [string]::IsNullOrEmpty($item.LinkType)) -or $isReparse -or ($item.Mode -match 'l')
}

function Remove-Owned([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($null -eq $item) { return }
    # A junction or symlink is unlinked with rmdir; recursing through it would
    # delete the directory it points at. PowerShell 5.1 leaves LinkType empty for
    # some junctions, so reparse-point attributes and Mode are checked as well.
    if (Test-ReparseLink $item) {
        if ($DryRun) { Write-Host "  (dry-run) unlink $Path" } else { cmd /c rmdir "$Path" | Out-Null }
    } else {
        if ($DryRun) { Write-Host "  (dry-run) remove $Path" } else { Remove-Item -LiteralPath $Path -Recurse -Force }
    }
}

foreach ($name in $owned) {
    $old = Join-Path $dst $name
    if (Test-Path -LiteralPath $old) { Remove-Owned $old }
}

function Get-TreeHash([string]$Path) {
    $items = Get-ChildItem -LiteralPath $Path -Recurse -File | Sort-Object FullName
    $sb = New-Object System.Text.StringBuilder
    foreach ($f in $items) {
        $rel = $f.FullName.Substring($Path.Length).TrimStart('\')
        $h = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
        [void]$sb.Append($rel).Append('|').Append($h).Append("`n")
    }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($sb.ToString())
    ($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) -join ''
}

$added = @()
$untouched = @()
$skipped = @()
Get-ChildItem -LiteralPath $src -Directory | ForEach-Object {
    if (-not (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md'))) { return }
    $target = Join-Path $dst $_.Name
    if (Test-Path -LiteralPath $target) {
        $existing = Get-Item -LiteralPath $target -Force
        if (($owned -contains $_.Name) -or (Test-ReparseLink $existing)) {
            # ours, or a junction/symlink that Kilo cannot scan: unlink and replace
            Remove-Owned $target
        } else {
            # Not created by us. If it is already byte-identical to upstream, leave it
            # exactly as it is and keep it out of the manifest, so a later hand edit is
            # never silently overwritten. Otherwise warn and leave it untouched too.
            if ((Get-TreeHash $target) -eq (Get-TreeHash $_.FullName)) {
                Write-Host "  = $($_.Name) already identical, left untouched (not managed)"
                $untouched += $_.Name
            } else {
                Write-Warning "skip $($_.Name): existing directory differs from upstream and was not created by this script"
                $skipped += $_.Name
            }
            return
        }
    }
    if ($DryRun) {
        Write-Host "  (dry-run) copy $($_.Name)"
    } else {
        Copy-Item -LiteralPath $_.FullName -Destination $target -Recurse
    }
    $added += $_.Name
}

if (-not $DryRun) {
    $added | Sort-Object | Set-Content -LiteralPath $manifest -Encoding UTF8
}

$total = 0
if (Test-Path -LiteralPath $dst) {
    $total = (Get-ChildItem -LiteralPath $dst -Directory | Measure-Object).Count
}
Write-Host ("synced {0} ARIS skills into {1}; {2} already-identical left alone; {3} differing left alone; store now holds {4} dirs" -f `
    $added.Count, $dst, $untouched.Count, $skipped.Count, $total)
