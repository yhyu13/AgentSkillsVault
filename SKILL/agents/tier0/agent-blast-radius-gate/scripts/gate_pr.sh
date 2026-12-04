#!/usr/bin/env bash
# 参考实现：CI 里怎么用 blast_radius.py 做「谁能自动合并」的判据。
#
#   bash scripts/gate_pr.sh my-cards/change.json my-cards/review-policy.json
#
# 退出码（CI 直接读这个）：
#   0  可以自动合并（band=GREEN 且策略允许）；窗口由外部计时器负责
#   1  必须人审（band=RED，或策略要求人点）
#   2  卡片或策略本身不可用 —— 不要当成「可以合并」
#
# 这个脚本不合并任何东西：合并在 CI 的下一步，由人决定要不要接。
set -u
# Windows 控制台默认 GBK：不设这个，Python 打印中文会直接崩
export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1
PY=python
command -v python >/dev/null 2>&1 || PY=python3
CARD="${1:-my-cards/change.json}"
POLICY="${2:-my-cards/review-policy.json}"
echo "GATE: card=$CARD policy=$POLICY"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ ! -f "$CARD" ]; then
  echo "GATE: 没有改动卡 $CARD —— 卡片不可用，不能当成通过"
  exit 2
fi
if [ ! -f "$POLICY" ]; then
  echo "GATE: 策略文件 $POLICY 读不到 —— 不能退回内置默认（那会把门自己改松）"
  exit 2
fi

ARGS=(--json --policy "$POLICY")
JSON="$("$PY" "$HERE/blast_radius.py" "$CARD" "${ARGS[@]}" 2>&1)"
RC=$?
if [ $RC -eq 2 ]; then
  echo "GATE: 卡片不可用，不能当成通过"
  echo "$JSON"
  exit 2
fi

"$PY" - "$JSON" <<'PY'
import json, sys
raw = sys.argv[1]
try:
    d = json.loads(raw)
except json.JSONDecodeError:
    print("GATE: 解析不了 blast_radius 的输出，按 RED 处理")
    print(raw[:400])
    sys.exit(2)
band, review = d["band"], d["review"]
print("GATE: %s score=%s review=%s proof=%s"
      % (band, d["score"], review, "有" if d.get("proof_present") else "缺"))
for line in d.get("short_circuit") or []:
    print("  短路：%s" % line)
if band != "GREEN" or not d.get("auto_merge"):
    print("GATE: 需要人 —— %s" % d["proof"])
    sys.exit(1)
print("GATE: 允许自动合并（进入窗口，无人反对再合）")
sys.exit(0)
PY
