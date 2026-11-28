#!/usr/bin/env bash
# Verify an ARIS install: repo freshness, skill counts, CLI, reviewer, host MCP wiring.
# Usage: verify_aris_env.sh [ARIS_REPO] [PROJECT_DIR] [ARIS_BIN] [--probe]
#   --probe  also sends one real 1-line request to the executor (costs a fraction of a cent)
# Exit 0 when every hard check passes; FAIL lines explain what to fix.
set -u

PROBE=0
positionals=()
for arg in "$@"; do
  case "$arg" in
    --probe) PROBE=1 ;;
    *)       positionals+=("$arg") ;;
  esac
done

REPO="${positionals[0]:-$HOME/Auto-claude-code-research-in-sleep-main}"
PROJECT="${positionals[1]:-$(pwd)}"
ARIS_BIN="${positionals[2]:-$HOME/bin/aris.exe}"
UPSTREAM_URL="https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep.git"

fail=0
ok()   { printf 'PASS  %s\n' "$1"; }
bad()  { printf 'FAIL  %s\n' "$1"; fail=$((fail + 1)); }
warn() { printf 'WARN  %s\n' "$1"; }

echo "== ARIS environment check =="
echo "repo:    $REPO"
echo "project: $PROJECT"
echo

# 1. repo and upstream
if [ -d "$REPO/.git" ]; then
  head_sha=$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)
  if git -C "$REPO" remote get-url upstream >/dev/null 2>&1; then
    if timeout 60 git -C "$REPO" fetch upstream main --quiet 2>/dev/null; then
      behind=$(git -C "$REPO" rev-list --count HEAD..upstream/main 2>/dev/null || echo "")
      case "$behind" in
        0)    ok "repo present, HEAD=$head_sha, up to date with upstream/main" ;;
        ''|*[!0-9]*) warn "repo present, HEAD=$head_sha, could not count commits behind upstream" ;;
        *)    warn "repo present, HEAD=$head_sha, behind upstream/main by $behind commit(s) - run: git rebase upstream/main" ;;
      esac
    else
      warn "repo present, HEAD=$head_sha, upstream fetch failed (network or proxy) - freshness not verified"
    fi
  else
    warn "repo present, HEAD=$head_sha, no 'upstream' remote (add $UPSTREAM_URL)"
  fi
else
  bad "no git repo at $REPO - clone it first"
fi

# 2. skill count in the repo
if [ -d "$REPO/skills" ]; then
  n=$(find "$REPO/skills" -mindepth 2 -maxdepth 2 -name SKILL.md | wc -l | tr -d ' ')
  if [ "$n" -ge 80 ]; then ok "upstream skills with SKILL.md: $n"; else bad "only $n skills found - repo looks stale or partial"; fi
else
  bad "no skills/ directory under $REPO"
fi

# 3. CLI
if [ -x "$ARIS_BIN" ] || command -v "$ARIS_BIN" >/dev/null 2>&1; then
  vout=$("$ARIS_BIN" --version 2>/dev/null | tr -d '\r')
  ver=$(printf '%s\n' "$vout" | grep -i 'version' | grep -v -i 'license' | head -1 | tr -s ' ')
  # wording may change between releases: fall back to the first non-empty line
  [ -z "$ver" ] && ver=$(printf '%s\n' "$vout" | grep -v '^[[:space:]]*$' | head -1)
  if [ -n "$ver" ]; then ok "aris CLI: $ver"; else bad "aris binary exists but --version printed nothing"; fi
else
  bad "aris binary not found at $ARIS_BIN (download the windows-x64 zip from releases)"
fi

# 4. doctor: executor + reviewer
if command -v "$ARIS_BIN" >/dev/null 2>&1 || [ -x "$ARIS_BIN" ]; then
  # ARIS reads MCP servers from <config_home>/settings.json; prefer a project-local home
  if [ -f "$PROJECT/.aris-home/settings.json" ]; then
    if command -v cygpath >/dev/null 2>&1; then
      export CLAUDE_CONFIG_HOME="$(cygpath -w "$PROJECT/.aris-home")"
    else
      export CLAUDE_CONFIG_HOME="$PROJECT/.aris-home"
    fi
  fi
  doc=$("$ARIS_BIN" doctor 2>&1 | tr -d '\r')
  ex=$(printf '%s\n' "$doc" | grep -m1 -E 'Executor:' || true)
  rv=$(printf '%s\n' "$doc" | grep -m1 -E 'Reviewer( API)?:' || true)
  [ -n "$ex" ] && ok "${ex# }" || bad "doctor printed no Executor line - ARIS-Code host is not wired"
  case "$rv" in
    *"NOT FOUND"*) bad "${rv# } - reviewer credentials missing" ;;
    "")            bad "doctor printed no Reviewer line - ARIS-Code host cannot review" ;;
    *)             ok "${rv# }" ;;
  esac
  printf '%s\n' "$doc" | grep -q 'MCP servers:' && ok "doctor reports MCP servers configured" || bad "no MCP servers registered for ARIS (write \$CLAUDE_CONFIG_HOME/settings.json)"

  # "API auth: NOT FOUND" refers to the default Anthropic key. It only means the
  # executor is unusable when Anthropic is the executor; a custom OpenAI-compatible
  # executor carries its own key, which this line says nothing about. The probe runs
  # first so a verified custom executor is not reported as unverified afterwards.
  auth_missing=0
  auth_line=$(printf '%s\n' "$doc" | grep -m1 -i 'API auth:' || true)
  printf '%s' "$auth_line" | grep -qi 'NOT FOUND' && auth_missing=1

  probe_ok=0
  if [ "$PROBE" -eq 1 ]; then
    if out=$("$ARIS_BIN" --permission-mode read-only "Reply with exactly: ARIS_PROBE_OK" 2>&1 | tr -d '\r') \
       && printf '%s' "$out" | grep -q 'ARIS_PROBE_OK'; then
      probe_ok=1
      ok "live executor probe returned ARIS_PROBE_OK (credentials work)"
    else
      bad "live executor probe failed - credentials or model name rejected"
    fi
  fi

  if [ "$auth_missing" -eq 1 ]; then
    case "$ex" in
      *Anthropic*) bad "executor is Anthropic but API auth is NOT FOUND - set the key or switch provider" ;;
      *) if [ "$probe_ok" -eq 1 ]; then
           ok "custom executor credentials verified by the live probe"
         else
           warn "API auth: NOT FOUND is the default Anthropic key; the custom executor key was not verified - run with --probe for a real call"
         fi ;;
    esac
  fi
else
  bad "skipping doctor (no binary) - ARIS-Code host not verified"
fi

# 5. host skill stores (only for hosts whose CLI is actually installed)
check_store() {
  dir="$1"; name="$2"; cli="$3"
  if ! command -v "$cli" >/dev/null 2>&1; then
    warn "$name CLI not on PATH - store not checked (single-host install is fine)"
    return
  fi
  if [ ! -d "$dir" ]; then bad "$name store missing: $dir"; return; fi
  # count real skills (a SKILL.md reachable through the entry), not raw entries
  cnt=0
  for d in "$dir"/*; do
    [ -e "$d/SKILL.md" ] && cnt=$((cnt + 1))
  done
  if [ "$cnt" -ge 50 ]; then ok "$name skills linked: $cnt"; else bad "$name store holds only $cnt skills - re-run the host install step"; fi
}
check_store "$PROJECT/.claude/skills" "Claude Code" claude
check_store "$PROJECT/.kilo/skills" "Kilo Code" kilo

# 6. MCP wiring per host (best effort, short timeout)
if command -v claude >/dev/null 2>&1; then
  if (cd "$PROJECT" && timeout 60 claude mcp list 2>/dev/null | grep -qi 'llm-chat\|claude-review'); then
    ok "Claude Code sees a review MCP server"
  else
    bad "Claude Code does not list llm-chat/claude-review (check project .mcp.json)"
  fi
else
  warn "claude CLI not on PATH - Claude Code host not verified"
fi
if command -v kilo >/dev/null 2>&1; then
  if (cd "$PROJECT" && timeout 60 kilo mcp list 2>/dev/null | grep -qi 'llm-chat\|claude-review'); then
    ok "Kilo sees a review MCP server"
  else
    bad "Kilo does not list llm-chat/claude-review (check project kilo.json)"
  fi
else
  warn "kilo CLI not on PATH - Kilo host not verified"
fi

echo
if [ "$fail" -eq 0 ]; then
  echo "RESULT: all hard checks passed"
  exit 0
fi
echo "RESULT: $fail hard check(s) failed - fix the FAIL lines above"
exit 1
