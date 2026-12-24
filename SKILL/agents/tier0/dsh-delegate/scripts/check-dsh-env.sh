#!/usr/bin/env bash
# check-dsh-env.sh — read-only environment check for the dsh-delegate skill.
# Prints: dsh binary path + version, DSH_HOME profile list, cli-worker
# presence, and the composed agent-default-model from --dump-config.
# Never boots the profile, never calls a model, never writes config.
# Exit codes: 0 = binary + cli-worker + dump-config all OK; 1 = something missing.

fail=0

echo "== dsh binary =="
cmd=""
for cand in dsh dsh.cmd; do
  if command -v "$cand" >/dev/null 2>&1; then cmd="$cand"; break; fi
done
if [ -n "$cmd" ]; then
  echo "path:    $(command -v "$cmd")"
  ver="$("$cmd" --version 2>/dev/null)"
  echo "version: $ver (exit $?)"
else
  echo "FAIL: dsh / dsh.cmd not found on PATH"
  fail=1
fi

echo ""
echo "== DSH_HOME / profiles =="
dsh_home="${DSH_HOME:-$HOME/.dsh}"
echo "DSH_HOME: $dsh_home"
profiles_dir="$dsh_home/profiles"
if [ -d "$profiles_dir" ]; then
  echo "profiles: $(ls -1 "$profiles_dir" | tr '\n' ' ')"
  if [ -d "$profiles_dir/cli-worker" ]; then
    echo "cli-worker: present"
  else
    echo "FAIL: cli-worker profile not found under $profiles_dir"
    fail=1
  fi
else
  echo "FAIL: profiles directory not found: $profiles_dir"
  fail=1
fi

echo ""
echo "== cli-worker composed default model (--dump-config) =="
if [ -n "$cmd" ] && [ "$fail" -eq 0 ]; then
  if dump="$("$cmd" --profile cli-worker --dump-config 2>/dev/null)"; then
    # Only model-related lines; drop anything secret-looking first.
    printf '%s\n' "$dump" \
      | grep -viE 'api[-_]?key|token|secret|password|credential' \
      | grep -E 'agent-default-model|provider:|model:' \
      | head -n 6 | sed 's/^ */  /'
    echo "dump-config lines: $(printf '%s\n' "$dump" | wc -l)"
  else
    echo "FAIL: --dump-config exited $?"
    fail=1
  fi
fi

echo ""
if [ "$fail" -ne 0 ]; then
  echo "RESULT: FAIL - fix the items above or fall back to the main session (see SKILL.md)."
  exit 1
fi
echo "RESULT: PASS - dsh + cli-worker are usable for delegation."
exit 0
