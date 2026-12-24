# Regenerate scripts/install-manifest.txt from the vault contents.
#
# Source of truth for WHICH skills get installed:
#   1. every curated (non-vendor) skill dir in the vault that contains SKILL.md
#   2. an explicit list of vendor-sourced skills (vendor/<repo>/... paths)
#   3. an explicit list of host-local skills (installed outside this vault)
#
# Curated wins over vendor when both provide the same skill name.
# Host-local skills are never overwritten by this script.
#
# Usage: pwsh -NoProfile -File scripts/build-manifest.ps1               (macOS/Linux)
#        powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-manifest.ps1
#        powershell ... -File scripts/build-manifest.ps1 -TopBandsPerCategory 2
#        powershell ... -File scripts/build-manifest.ps1 -NoBandFilter
#
# Install scope (how many skill bands per category are installed at all) is read
# from scripts/install-scope.json when present; CLI switches override it.
# The band is the tierN directory of SKILL/<category>/tierN/<skill> set by
# docs/skill-capacity-audit/rearrange-tiers.ps1.

param(
  [string]$Vault = (Split-Path -Parent $PSScriptRoot),
  [int]$TopBandsPerCategory = -1,   # -1 = use scripts/install-scope.json, 0 = no limit
  [switch]$NoBandFilter,
  [string]$OutFile = '',            # write the manifest here instead (freshness probe)
  [switch]$Quiet,
  [string]$Mode = '',               # 'skills' (default) or 'hubs' (22 aggregated front doors)
  [string]$HoldbackOut = '',        # write the hold-back list here instead
  [string]$PreviewV2 = ''           # optional NEW directory for a v2 what-if run only
)

$ErrorActionPreference = 'Continue'
# `$IsWindows` only exists on PowerShell 6+; 5.1 ($null) means Windows.
$script:OnWindows = if ($null -ne $IsWindows) { $IsWindows } else { $true }

# Scope mode: 'skills' = curated leaves under the policy in install-scope.json;
# 'hubs' = only the 22 aggregated front doors under docs/skill-consolidation/hubs.
$scopeMode = 'skills'
$scopeCfgPath = Join-Path (Join-Path $Vault 'scripts') 'install-scope.json'
if (Test-Path -LiteralPath $scopeCfgPath) {
  try {
    $scopeCfg = Get-Content -LiteralPath $scopeCfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($scopeCfg.mode) { $scopeMode = [string]$scopeCfg.mode }
  } catch { }
}
if ($Mode) { $scopeMode = $Mode }



# Tier assignment: which skills stay in the harness's always-visible listing.
# scripts/skill-tiers.txt is the hand-edited source of truth; this file is
# regenerated from it, so never hand-edit install-manifest.txt.
$TierFile = Join-Path (Join-Path $Vault 'scripts') 'skill-tiers.txt'
$tiers = @{}
if (Test-Path -LiteralPath $TierFile) {
  foreach ($line in (Get-Content -LiteralPath $TierFile -Encoding UTF8)) {
    $l = $line.Trim()
    if (-not $l -or $l.StartsWith('#') -or $l -notmatch '\|') { continue }
    $p = $l -split '\|', 2
    $tiers[$p[0].Trim()] = $p[1].Trim().ToUpper()
  }
}
$untiered = New-Object System.Collections.Generic.List[string]
function Get-Tier([string]$name) {
  if ($tiers.ContainsKey($name)) { return $tiers[$name] }
  $untiered.Add($name)
  return 'A'   # unlisted skills default to visible; verify-capacity.ps1 flags them
}

# Vendor-sourced skills to install, as "<name>|<relative-vendor-path>".
# Skills retired by the 2026-10-25 defect audit are NOT here any more; their
# upstream copy stays under vendor/ and REMOVED-SKILLS.md records why.
$VendorSkills = @(
  'algorithmic-art|vendor/anthropics-skills/skills/algorithmic-art',
  'canvas-design|vendor/anthropics-skills/skills/canvas-design',
  'claude-api|vendor/anthropics-skills/skills/claude-api',
  'discernment-nudge|vendor/anthropics-skills/skills/discernment-nudge',
  'slack-gif-creator|vendor/anthropics-skills/skills/slack-gif-creator',
  'web-artifacts-builder|vendor/anthropics-skills/skills/web-artifacts-builder',
  'xlsx|vendor/anthropics-skills/skills/xlsx',
  'browser-automation|vendor/claude-skills/engineering/skills/browser-automation',
  'deep-research|vendor/claude-skills/research/deep-research/skills/deep-research',
  'investment-masters|vendor/investment-masters'
)
# docx, pdf and pptx were promoted to curated copies under SKILL/content on
# 2026-10-25: a vendored file must not be edited in place (it is lost on
# `git submodule update`), and the description had to be rewritten so the
# document skills stop shadowing each other. The vendor copies stay as the
# upstream record.

# Host-local skills: installed by hand from outside this vault. Never overwritten.
#
# RETIRED 2026-11-08: the four Kimi v1 game skills (game-proto-validation,
# blender-game-assets, engine-project-agent, game-liveops-assist) used to be
# listed here. Their real directories lived in ~/.agents and were destroyed on
# 2026-11-05 by the old HOST branch of sync-skills.ps1, which deleted a
# non-junction dir before linking - leaving ~/.claude and ~/.agents pointing at
# each other. Nothing is left on disk (searched C:\Users\yuhang and D:\GitRepo-AI),
# and the vault's -v2 successors ship the same skills. The dead links were
# removed and the names are blocked by .kilo/removed-skills.txt.
# See KNOWLEDGE.md "Skill store incident".
$HostSkills = @()

# docs/ holds reference material and retired-skill archives, not installable skills.
# TEMPLATE* 是模板仓（submodule）：里面的 .claude/skills/ 是随模板分发的副本，
# 不是 vault 的 curated 技能——扫进来会覆盖同名技能。
# TEMPLATE is a submodule reference repo (Agent_Template_Repo_Setup1); its
# embedded .claude/skills/ copies must never enter the curated install list.
# Worktrees inside the repo (.cindy-worktrees/, .worktrees/) are full copies of
# this same tree — scanning them made the manifest point at throwaway copies.
# `examples/` is a skill PAYLOAD dir (AGENTS.md), so a SKILL.md inside it is a
# demo attached to its parent skill, not a peer skill. agent-eval-loop ships
# examples/01-bug-repro-skill/SKILL.md as a worked example; without this skip it
# became an install entry of its own.
# DISTILLED/ 是第三方 skill 的快照区（如 DISTILLED/opc-team），只做归档与评分，
# 未走 provenance / 审计，绝不能进安装清单——否则 sync 会把它装进 14 个 store。
# `examples/` is a skill PAYLOAD dir (AGENTS.md), so a SKILL.md inside it is a
# demo attached to its parent skill, not a peer skill. agent-eval-loop ships
# examples/01-bug-repro-skill/SKILL.md as a worked example; without this skip it
# became an install entry of its own.
#
# 第二种写法专治「主理人 skill」：`SKILL/<cat>/tier<N>/<leaf>/skills/` 是内嵌的
# 子 skill（humanize-ppt-team-lead 挂 5 个、opc-orchestrator 挂 8 个），是 payload
# 不是同级 skill。不跳过的话一个包会炸成 6/9 条安装条目，其中几条还与仓内同名
# skill（html-ppt）相撞。这里必须锚定 `tier<N>/<leaf>/skills/`，不能写成
# 通用 `skills`——`SKILL/software-development/mattpocock/skills/...`、
# `SKILL/video/tier2/video-use/skills/`、pstack 的 `references/upstream/.../skills`
# 都是真正在用的路径，通用匹配会把它们一起吞掉。

$skipDirs = '[\\/](\.git|\.github|\.changeset|\.claude-plugin|\.out-of-scope|\.cindy-worktrees|\.worktrees|\.scratch|node_modules|archived|vendor|docs|examples|DISTILLED|TEMPLATE[A-Za-z0-9_-]*)[\\/]|[\\/]tier\d[\\/][^\\/]+[\\/]skills[\\/]'

$curated = @{}
Get-ChildItem -LiteralPath $Vault -Recurse -Directory -ErrorAction SilentlyContinue |
  # Match the VAULT-RELATIVE path, never the absolute one: when the vault itself
  # lives under .cindy-worktrees\<name> (Claude Code worktree checkouts do
  # exactly that), every absolute path contains that segment and the whole tree
  # was skipped - producing a 10-line manifest that sync would then obey.
  Where-Object { $_.FullName.Substring($Vault.Length).TrimEnd('\') -notmatch $skipDirs } |
  Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') } |
  # Longest path first: the curated set is keyed by leaf directory name, so
  # when a skill directory contains a nested copy of itself the shallow one
  # must win. The map is written below, so the FIRST assignment wins —
  # hence descending sort. (Ascending sort let the deepest copy overwrite
  # the shallow one and pointed the manifest at worktree copies.)
  Sort-Object { $_.FullName.Length } -Descending |
  ForEach-Object {
    $rel = $_.FullName.Substring($Vault.Length).TrimStart('\','/').Replace('\','/')
    if (-not $curated.ContainsKey($_.Name)) { $curated[$_.Name] = $rel }
  }

# A skill directory that is itself a submodule, checked out without --init, is an
# empty dir: it has no SKILL.md, so it silently drops out of the curated set and the
# next sync removes it from every store. Silence is the wrong default here — report it.
$submodulePaths = @()
if (Test-Path -LiteralPath (Join-Path $Vault '.gitmodules')) {
  $submodulePaths = Get-Content -LiteralPath (Join-Path $Vault '.gitmodules') |
    Where-Object { $_ -match '^\s*path\s*=' } |
    ForEach-Object { ($_ -split '=', 2)[1].Trim().Replace([string][char]92, '/') }
}
$emptySubmodules = @()
foreach ($sub in $submodulePaths) {
  if ($sub -notlike 'SKILL/*') { continue }
  $full = Join-Path $Vault $sub
  if (-not (Test-Path -LiteralPath $full)) { continue }
  $entries = @(Get-ChildItem -LiteralPath $full -Force -ErrorAction SilentlyContinue)
  if ($entries.Count -eq 0) {
    $emptySubmodules += $sub
    Write-Warning ("skill submodule not initialised (empty, will be dropped from the manifest): {0}" -f $sub)
  }
}
if ($emptySubmodules.Count -gt 0) {
  Write-Warning ("{0} skill submodule(s) empty. Run: git submodule update --init --recursive" -f $emptySubmodules.Count)
}

$rows = New-Object System.Collections.Generic.List[object]

foreach ($k in ($curated.Keys | Sort-Object)) {
  $rows.Add([pscustomobject]@{ Name = $k; Source = $curated[$k]; Kind = 'curated' })
}
foreach ($v in $VendorSkills) {
  $p = $v -split '\|', 2
  $rows.Add([pscustomobject]@{ Name = $p[0]; Source = $p[1]; Kind = 'vendor' })
}
foreach ($h in $HostSkills) {
  $rows.Add([pscustomobject]@{ Name = $h; Source = 'HOST'; Kind = 'host' })
}

# Curated beats vendor for the same name; host always wins.
$winner = @{}
foreach ($r in $rows) {
  if (-not $winner.ContainsKey($r.Name)) { $winner[$r.Name] = $r; continue }
  $cur = $winner[$r.Name]
  if ($cur.Kind -eq 'host') { continue }
  if ($cur.Kind -eq 'curated' -and $r.Kind -eq 'vendor') { continue }
  $winner[$r.Name] = $r
}

# --- install scope ---------------------------------------------------------
# Two rules, checked in this order:
#
#   keepSharePerCategory (2026-11-20, default) — rank each category by the
#     selection score from scripts/install_scores.py and keep the top share.
#     A PASS on the behavioural trigger test is an override: evidence beats quota.
#   topBandsPerCategory (2026-11-13, LEGACY) — keep the top N absolute bands.
#     Dropped because the band is a capacity bucket that caps docs-only skills at
#     7.5 (no payload dirs, no script => 3 of 10 points unreachable), so one
#     category kept 51/54 while another kept 4/37.
#
# The band is the tierN directory of SKILL/<category>/tierN/<skill> set by
# docs/skill-capacity-audit/rearrange-tiers.ps1.
$effectiveTop = 0
$effectiveShare = 0.0
$minKeep = 3
$keepMinScore = 0.0
if (-not $NoBandFilter) {
  if ($TopBandsPerCategory -ge 0) {
    $effectiveTop = $TopBandsPerCategory
  } else {
    $scopeFile = Join-Path (Join-Path $Vault 'scripts') 'install-scope.json'
    if (Test-Path -LiteralPath $scopeFile) {
      try {
        $scope = Get-Content -LiteralPath $scopeFile -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($null -ne $scope.keepSharePerCategory) {
          $effectiveShare = [double]$scope.keepSharePerCategory
        } elseif ($null -ne $scope.topBandsPerCategory) {
          $effectiveTop = [int]$scope.topBandsPerCategory
        }
        if ($null -ne $scope.minKeepPerCategory) { $minKeep = [int]$scope.minKeepPerCategory }
        if ($null -ne $scope.keepMinScore) { $keepMinScore = [double]$scope.keepMinScore }
      } catch {
        Write-Warning ("install-scope.json is unreadable, installing every band: {0}" -f $_)
      }
    }
  }
}

# Keep the published rollout reproducible. Never overwrite the live manifest
# or holdback when previewing a different rubric.
$scoreRubric = 'v1'
if ($PreviewV2) {
  if ($OutFile -or $HoldbackOut -or $effectiveShare -le 0 -or $scopeMode -ne 'skills') {
    throw 'PreviewV2 requires relative ranking and owns both output paths.'
  }
  $preview = [System.IO.Path]::GetFullPath($PreviewV2)
  if (Test-Path -LiteralPath $preview) { throw 'PreviewV2 requires a new directory.' }
  [void](New-Item -Path $preview -ItemType Directory -ErrorAction Stop)
  $OutFile = Join-Path $preview 'install-manifest.txt'
  $scoreRubric = 'v2'
}

$excluded = @{}
$pinned = @{}
if ($null -ne $scope -and $null -ne $scope.pinnedSkills) {
  foreach ($p in @($scope.pinnedSkills)) {
    $pn = ([string]$p).Trim()
    if ($pn) { $pinned[$pn] = $true }
  }
}
if ($effectiveShare -gt 0) {
  # --- relative ranking inside each category --------------------------------
  $scores = @{}
  $scoresScript = Join-Path $PSScriptRoot 'install_scores.py'
  if (Test-Path -LiteralPath $scoresScript) {
    $py = if ($env:PYTHON) { $env:PYTHON } elseif ($script:OnWindows) { 'python' } else { 'python3' }
    $jsonLines = & $py $scoresScript --json --rubric $scoreRubric --root (Join-Path $Vault "SKILL") 2>$null
    if ($LASTEXITCODE -ne 0) {
      throw ("install_scores.py failed (exit {0}); install scope cannot be computed. " -f $LASTEXITCODE) +
            'Fix the scorer rather than falling back to a band rule that hides the problem.'
    }
    foreach ($ln in $jsonLines) {
      if (-not $ln) { continue }
      $row = $ln | ConvertFrom-Json
      $scores[$row.skill] = $row
    }
  }

  if ($scores.Count -gt 0 -and $curated.Count -eq 0) {
    throw 'The evaluator found skills but manifest discovery returned no curated entries.'
  }
  if ($PreviewV2) {
    $missing = @($curated.Keys | Where-Object { -not $scores.ContainsKey($_) })
    if ($missing.Count -or $scores.Count -ne $curated.Count) {
      throw 'Preview inventory differs from the curated manifest. Check scoring and discovery.'
    }
  }
  $byCat = @{}
  foreach ($r in $winner.Values) {
    if ($r.Kind -ne 'curated') { continue }
    if ($r.Source -notmatch '^SKILL/([^/]+)/(tier[0-9])/') { continue }
    $cat = $Matches[1]
    if (-not $byCat.ContainsKey($cat)) { $byCat[$cat] = New-Object System.Collections.Generic.List[object] }
    $byCat[$cat].Add($r)
  }
  $sortKeys = @(
    # Ranking key: selection score desc, then name for a stable, reviewable cut.
    # A skill with no score row is kept (fail-open) so a freshly added skill is
    # never silently uninstalled; it sorts last but survives the quota.
    @{ Expression = { if ($scores.ContainsKey($_.Name)) { $scores[$_.Name].select } else { -1 } }; Descending = $true },
    @{ Expression = { $_.Name }; Descending = $false }
  )
  foreach ($cat in $byCat.Keys) {
    $members = @($byCat[$cat] | Sort-Object -Property $sortKeys)
    $nMembers = $members.Count
    $quota = [int][math]::Ceiling($nMembers * $effectiveShare)
    if ($quota -lt $minKeep) { $quota = $minKeep }
    if ($quota -ge $nMembers) { continue }
    for ($i = 0; $i -lt $nMembers; $i++) {
      $name = $members[$i].Name
      if ($i -lt $quota) { continue }
      # Evidence override: a PASS means it fired correctly on a real prompt.
      if ($scores.ContainsKey($name) -and $scores[$name].behavioral -eq 'PASS') { continue }
      # Absolute floor: a high-scoring skill is not dropped just because its
      # category happens to be crowded with other high scorers.
      if ($keepMinScore -gt 0 -and $scores.ContainsKey($name) -and
          [double]$scores[$name].select -ge $keepMinScore) { continue }
      $excluded[$name] = [pscustomobject]@{
        Source       = $members[$i].Source
        Band         = if ($scores.ContainsKey($name)) { $scores[$name].band } else { '' }
        Category     = $cat
        Select       = if ($scores.ContainsKey($name)) { $scores[$name].select } else { $null }
        Capacity     = if ($scores.ContainsKey($name)) { $scores[$name].capacity } else { $null }
        Behavioral   = if ($scores.ContainsKey($name)) { $scores[$name].behavioral } else { '' }
      }
    }
  }
} elseif ($effectiveTop -gt 0) {
  $byCat = @{}
  foreach ($r in $winner.Values) {
    if ($r.Kind -ne 'curated') { continue }
    if ($r.Source -notmatch '^SKILL/([^/]+)/(tier[0-9])/') { continue }
    $cat = $Matches[1]; $band = $Matches[2]
    if (-not $byCat.ContainsKey($cat)) { $byCat[$cat] = @{} }
    if (-not $byCat[$cat].ContainsKey($band)) { $byCat[$cat][$band] = New-Object System.Collections.Generic.List[string] }
    $byCat[$cat][$band].Add($r.Name)
  }
  foreach ($cat in $byCat.Keys) {
    $bands = @($byCat[$cat].Keys | Sort-Object)   # tier0 < tier1 < ... < tier4
    $keep = @($bands | Select-Object -First $effectiveTop)
    foreach ($b in $bands) {
      if ($keep -contains $b) { continue }
      foreach ($n in $byCat[$cat][$b]) {
        $excluded[$n] = [pscustomobject]@{ Source = $winner[$n].Source; Band = $b; Category = $cat }
      }
    }
  }
}

# Explicit pins: named skills survive the share cut (install-scope.json -> pinnedSkills).
foreach ($p in @($pinned.Keys)) {
  if ($excluded.ContainsKey($p)) { $excluded.Remove($p) }
}

$out = if ($OutFile) { $OutFile } else { Join-Path (Join-Path $Vault 'scripts') 'install-manifest.txt' }
# Held-back skills get their own file so the CI gate can tell "deliberately not
# installed" apart from "forgotten". check_manifest.py reads it.
# When emitting a probe manifest elsewhere, the hold-back list follows it.
$holdOut = Join-Path (Split-Path $out -Parent) 'install-holdback.txt'
if (-not $NoBandFilter -and $scopeMode -eq 'hubs') {
  $catalogPath = Join-Path (Join-Path (Join-Path $Vault 'docs') 'skill-consolidation') 'hub-catalog.json'
  if (-not (Test-Path -LiteralPath $catalogPath)) {
    Write-Error ("hub mode requires hub-catalog.json: {0}" -f $catalogPath)
    exit 1
  }
  $catalog = Get-Content -LiteralPath $catalogPath -Raw -Encoding UTF8 | ConvertFrom-Json
  $hubLines = New-Object System.Collections.Generic.List[string]
  $hubLines.Add('# Install manifest - HUB MODE (22 aggregated front doors).')
  $hubLines.Add('# Generated by scripts/build-manifest.ps1 with install-scope.json mode=hubs.')
  $hubLines.Add('# Format: <hub-id>|<vault-relative-path>|A')
  $hubLines.Add('# All curated/vendor leaves are listed in install-holdback.txt and are pruned by -FullReinstall -Yes.')
  $hubLines.Add('')
  foreach ($hub in ($catalog.hubs | Sort-Object id)) {
    $hubLines.Add(('{0}|docs/skill-consolidation/hubs/{0}|A' -f $hub.id))
  }
  $holdLines = New-Object System.Collections.Generic.List[string]
  $holdLines.Add('# Skills held back in hub mode (vault leaves live on demand under SKILL/).')
  $holdLines.Add('# Format: <skill-name>|<band>|<category>')
  foreach ($name in ($curated.Keys | Sort-Object)) {
    $src = $curated[$name]
    if ($src -match '^SKILL/([^/]+)/(tier[0-9])/') {
      $holdLines.Add(('{0}|{1}|{2}' -f $name, $Matches[2], $Matches[1]))
    } else {
      $holdLines.Add(('{0}|unknown|curated' -f $name))
    }
  }
  foreach ($v in $VendorSkills) {
    $vp = $v -split '\|', 2
    $holdLines.Add(('{0}|vendor|vendor' -f $vp[0]))
  }
  [System.IO.File]::WriteAllLines($out, $hubLines, (New-Object System.Text.UTF8Encoding($false)))
  $holdTarget = if ($HoldbackOut) { $HoldbackOut } else { $holdOut }
  [System.IO.File]::WriteAllLines($holdTarget, $holdLines, (New-Object System.Text.UTF8Encoding($false)))
  if (-not $Quiet) {
    Write-Host ("hub manifest written: {0} hubs; holdback {1} leaves -> {2}" -f $catalog.hub_count, ($holdLines.Count - 2), $out)
  }
  exit 0
}

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add('# Install manifest — the authoritative list of user-level skills and their vault source.')
$lines.Add('#')
$lines.Add('# Format:  <skill-name>|<relative-path-in-vault>|<tier>')
$lines.Add('#          <skill-name>|HOST|<tier>   -> installed outside this vault; sync leaves it alone')
$lines.Add('# Lines starting with ''#'' and blank lines are ignored.')
$lines.Add('#')
$lines.Add('# Tier comes from scripts/skill-tiers.txt: A = always model-invocable,')
$lines.Add('# B = installed but hidden from auto-selection, C = not installed.')
$lines.Add('#')
$lines.Add('# THIS FILE IS GENERATED - edit scripts/skill-tiers.txt, not this file.')
$lines.Add('# Rules (see AGENTS.md):')
$lines.Add('#   * ~/.agents/skills/<name>   is the ONE real copy (primary store)')
$lines.Add('#   * ~/.claude, ~/.kilo, ~/.codex ... are junction views onto it (unless linkViews=false)')
$lines.Add('#   * a skill must appear here to be installed; unlisted skills are never auto-installed')
  $lines.Add('#   * removing a line here + deleting it from the stores is how a skill is retired')
  $lines.Add('#')
  $lines.Add('# Skills retired on 2026-10-25 by the defect audit are absent here and are')
  $lines.Add('# documented in REMOVED-SKILLS.md (reason + upstream copy kept for re-adding).')
  $lines.Add('#')
  $lines.Add('# Regenerate with: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-manifest.ps1')
  $lines.Add('#')
  if ($effectiveShare -gt 0) {
    $lines.Add('# INSTALL SCOPE: per category, the top {0:P0} of curated skills by selection score.' -f $effectiveShare)
    if ($PreviewV2) { $lines.Add('# PREVIEW v2 only. Static signals plus version-matched evidence.') }
    $lines.Add('# Score = capacity (scripts/install_scores.py) + behavioural/quality evidence;')
    $lines.Add('# a behavioural PASS is always installed. Set keepSharePerCategory to 0 to install everything.')
    $lines.Add('# Skills below the cut are listed as comments at the end of this file, with their score.')
  } elseif ($effectiveTop -gt 0) {
    $lines.Add('# INSTALL SCOPE (legacy): only the top {0} score band(s) of each category are installed.' -f $effectiveTop)
    $lines.Add('# Set scripts/install-scope.json -> {"topBandsPerCategory": 0} to install every band.')
    $lines.Add('# Skills below the cut are listed as comments at the end of this file.')
  } else {
    $lines.Add('# INSTALL SCOPE: every score band of every category is installed (no filter).')
  }
$lines.Add('')

foreach ($group in @('curated','vendor','host')) {
  $label = switch ($group) {
    'curated' { 'curated (vault-owned)' }
    'vendor'  { 'vendor-sourced (upstream submodules)' }
    'host'    { 'host-local (installed outside this vault; sync leaves them untouched)' }
  }
  $lines.Add("# --- $label ---")
  foreach ($r in ($winner.Values | Where-Object { $_.Kind -eq $group } | Sort-Object Name)) {
    if ($excluded.ContainsKey($r.Name)) { continue }
    $lines.Add(('{0}|{1}|{2}' -f $r.Name, $r.Source, (Get-Tier $r.Name)))
  }
  $lines.Add('')
}

if ($excluded.Count -gt 0) {
  if ($effectiveShare -gt 0) {
    $lines.Add('# --- not installed: below the top {0:P0} of its category by selection score ---' -f $effectiveShare)
    $lines.Add('# <name>|select=<selection score>|capacity=<shape score>|behavioural=<PASS|ABSTAIN|->')
  } else {
    $lines.Add('# --- not installed: below the top {0} band(s) of its category ---' -f $effectiveTop)
  }
  foreach ($name in ($excluded.Keys | Sort-Object)) {
    $e = $excluded[$name]
    if ($effectiveShare -gt 0) {
      $lines.Add(('# {0}|{1}|{2}|band={3}|category={4}|select={5}|capacity={6}|behavioural={7}' -f
        $name, $e.Source, (Get-Tier $name), $e.Band, $e.Category,
        ([double]$e.Select).ToString('0.0', [System.Globalization.CultureInfo]::InvariantCulture),
        ([double]$e.Capacity).ToString('0.0', [System.Globalization.CultureInfo]::InvariantCulture),
        $(if ($e.Behavioral) { $e.Behavioral } else { '-' })))
    } else {
      $lines.Add(('# {0}|{1}|{2}|band={3}|category={4}' -f $name, $e.Source, (Get-Tier $name), $e.Band, $e.Category))
    }
  }
  $lines.Add('')
}

[System.IO.File]::WriteAllLines($out, $lines, (New-Object System.Text.UTF8Encoding($false)))

# Machine-readable hold-back list, for scripts/check_manifest.py: a curated skill
# absent from the manifest is only an error when it is NOT listed here.
$holdLines = New-Object System.Collections.Generic.List[string]
$holdLines.Add('# Skills deliberately NOT installed: below the install-scope cut of their category.')
$holdLines.Add('# Generated by scripts/build-manifest.ps1 from scripts/install-scope.json - do not hand-edit.')
$holdLines.Add('# Format: <skill-name>|<band>|<category>')
foreach ($name in ($excluded.Keys | Sort-Object)) {
  $e = $excluded[$name]
  $holdLines.Add(('{0}|{1}|{2}' -f $name, $e.Band, $e.Category))
}
$holdTarget = if ($HoldbackOut) { $HoldbackOut } else { $holdOut }
[System.IO.File]::WriteAllLines($holdTarget, $holdLines, (New-Object System.Text.UTF8Encoding($false)))
if (-not $Quiet) {
  Write-Host ("manifest written: {0} skills installed ({1} held back), {2}" -f ($winner.Count - $excluded.Count), $excluded.Count, $out)
}
if ($untiered.Count -gt 0 -and -not $Quiet) {
  Write-Warning ("{0} skill(s) have no row in scripts/skill-tiers.txt and defaulted to tier A: {1}" -f $untiered.Count, ($untiered -join ', '))
}
