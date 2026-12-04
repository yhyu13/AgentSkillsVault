#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""环境隔离体检：自主权的上限由环境决定，不由嘱咐决定。

    python env_isolation_check.py isolation.json
    python env_isolation_check.py isolation.json --json
    python env_isolation_check.py --self-test

输入（见 templates/isolation.json）：

    {"shared_keys": [
       {"name": "ANTHROPIC_API_KEY", "scope": "read_only",
        "owner": "chief", "revoke_minutes": 2}
     ],
     "workers": [
       {"id": "chief", "sandbox": "container", "creds": "read_only",
        "merge": "none", "kill_switch": true, "shared_machine": true,
        "network": "scoped", "blast_ceiling": "RED"}
     ]}

字段取值：

    sandbox        container | vm | none
    creds          none | read_only | read_write
    merge          none | human | auto
    network        scoped | open
    blast_ceiling  声明这个 worker 打算管到的最高档位：none | GREEN | YELLOW | RED。
                   merge=auto 时必须正好是 GREEN——自动合并只对 GREEN 生效
    shared_keys[].scope   read_only | read_write
    shared_keys[].revoke_minutes   出事时撤回这把 key 要几分钟

判据（全部来自「控制住在环境里」这一条）：

* `kill_switch` 不是 true → FAIL E_NO_KILL：停不下来的一律不算可托管。
* `creds=read_write` 且 `shared_machine=true` → FAIL E_SHARED_KEY：
  一台机器上的 key，机器上每个 bot 都能用。
* `merge=auto` 但 `blast_ceiling` 不是 GREEN → FAIL E_MERGE_CEILING。
* `merge=auto` 但没有沙箱 → FAIL E_MERGE_NO_SANDBOX：自动合并必须跑在容器/虚拟机里。
* `creds=read_write` 且 `network=open` → FAIL E_OPEN_NET。
* `sandbox=none` 且 `creds!=none` → FAIL E_NO_SANDBOX。
* `shared_keys` 里有 `scope=read_write` → FAIL E_SHARED_WRITE_KEY；
  条目是字符串而不是对象 → FAIL E_KEY_SHAPE（没写范围就等于没说）。
* 缺 `sandbox` / `creds` / `merge` / `kill_switch` / `shared_machine` / `network` /
  `blast_ceiling` 任一 → FAIL E_MISSING：漏填不是安全默认。
* `merge=auto` 且 `creds=read_write` → FAIL E_MERGE_WRITE：合闸的手不该也能改代码。
* `shared_keys` 缺 `revoke_minutes` → FAIL E_NO_REVOKE；> 10 分钟 → WARN E_SLOW_REVOKE。

布尔字段必须是真布尔：`"true"` 这种字符串 → FAIL E_BAD_TYPE，不静默当 False。

退出码：0 = 没有 FAIL；1 = 有 FAIL；2 = 输入不可用。
"""
import argparse
import json
import sys

SANDBOX = ("container", "vm", "none")
CREDS = ("none", "read_only", "read_write")
MERGE = ("none", "human", "auto")
NETWORK = ("scoped", "open")
CEILING = ("none", "GREEN", "YELLOW", "RED")
KEY_SCOPE = ("read_only", "read_write")
BOOL_FIELDS = ("kill_switch", "shared_machine")


def _enum(wid, w, filed, allowed, fails, key=None):
    key = key or filed
    val = str(w.get(filed) or "").strip()
    if filed == "blast_ceiling":
        low = val.upper()
    else:
        low = val.lower()
    if low not in allowed:
        fails.append((wid, "E_BAD_" + filed.upper(),
                      "%s=%r 不在 %s 里" % (filed, val, "/".join(allowed))))
    return low


def check(doc):
    fails, warns = [], []
    if not isinstance(doc, dict):
        raise ValueError("顶层必须是对象")
    workers = doc.get("workers")
    if not isinstance(workers, list) or not workers:
        raise ValueError("workers 为空：没有 worker 就没有可体检的对象")

    ids = set()
    for i, w in enumerate(workers, 1):
        if not isinstance(w, dict):
            raise ValueError("workers 第 %d 项不是对象" % i)
        wid = str(w.get("id") or "").strip()
        if not wid:
            fails.append(("第 %d 个" % i, "E_NO_ID", "worker 缺 id"))
            continue
        if wid in ids:
            fails.append((wid, "E_DUP_ID", "id 重复"))
        ids.add(wid)

        missing = [f for f in ("sandbox", "creds", "merge", "kill_switch",
                               "shared_machine", "network", "blast_ceiling")
                   if f not in w]
        if missing:
            fails.append((wid, "E_MISSING",
                          "缺字段 %s：漏填不能当安全默认（这条曾被漏填绕过）"
                          % "/".join(missing)))
        bad_type = [f for f in BOOL_FIELDS if f in w and not isinstance(w[f], bool)]
        if bad_type:
            fails.append((wid, "E_BAD_TYPE",
                          "%s 必须是 true/false，不是字符串：%r"
                          % ("/".join(bad_type), {f: w[f] for f in bad_type})))

        sandbox = _enum(wid, w, "sandbox", SANDBOX, fails)
        creds = _enum(wid, w, "creds", CREDS, fails)
        merge = _enum(wid, w, "merge", MERGE, fails)
        net = _enum(wid, w, "network", NETWORK, fails)
        ceiling = _enum(wid, w, "blast_ceiling", CEILING, fails)

        kill = w.get("kill_switch") is True
        shared = w.get("shared_machine") is True

        if not kill:
            fails.append((wid, "E_NO_KILL", "没有 kill switch：停不下来的 worker 不给权限"))
        if creds == "read_write" and shared:
            fails.append((wid, "E_SHARED_KEY",
                          "共享机器 + 写权限 key：这台机器上每个 bot 都能用这把 key"))
        if merge == "auto" and ceiling != "GREEN":
            fails.append((wid, "E_MERGE_CEILING",
                          "merge=auto 但 blast_ceiling=%s：自动合并只对 GREEN 生效" % ceiling))
        if merge == "auto" and sandbox not in ("container", "vm"):
            fails.append((wid, "E_MERGE_NO_SANDBOX",
                          "merge=auto 但没有沙箱：自动合并必须跑在容器或虚拟机里"))
        if merge == "auto" and creds == "read_write":
            fails.append((wid, "E_MERGE_WRITE",
                          "自动合并 + 写权限：合闸的那只手不该也能改代码"))
        if creds == "read_write" and net == "open":
            fails.append((wid, "E_OPEN_NET", "写权限 + 不受限出网：凭据和代码都能被带走"))
        if sandbox == "none" and creds != "none":
            fails.append((wid, "E_NO_SANDBOX", "没有沙箱却有凭据"))

    if "shared_keys" not in doc:
        warns.append(("-", "W_NO_KEY_LIST",
                      "没有 shared_keys 段：明确写 [] 表示「没有共享 key」，别靠漏填"))
    keys = doc.get("shared_keys") or []
    if not isinstance(keys, list):
        raise ValueError("shared_keys 必须是数组")
    for i, k in enumerate(keys, 1):
        if not isinstance(k, dict):
            fails.append(("key %d" % i, "E_KEY_SHAPE",
                          "共享 key 必须写成对象（name/scope/owner/revoke_minutes），"
                          "只写一个字符串等于没说范围"))
            continue
        name = str(k.get("name") or "").strip()
        if not name:
            fails.append(("key %d" % i, "E_KEY_SHAPE", "共享 key 缺 name"))
        scope = str(k.get("scope") or "").strip().lower()
        if scope not in KEY_SCOPE:
            fails.append((name or "key %d" % i, "E_KEY_SHAPE",
                          "scope=%r 不在 %s" % (scope, "/".join(KEY_SCOPE))))
        elif scope == "read_write":
            fails.append((name, "E_SHARED_WRITE_KEY",
                          "写权限的 key 不共享：放到单独的 worker / 单独的机器上"))
        try:
            revoke = int(k.get("revoke_minutes"))
        except (TypeError, ValueError):
            revoke = -1
        if revoke < 0:
            fails.append((name or "key %d" % i, "E_NO_REVOKE",
                          "没写 revoke_minutes：出事时多久能撤回，得有人答得出来"))
        elif revoke > 10:
            warns.append((name, "E_SLOW_REVOKE",
                          "撤回要 %d 分钟：出事的窗口就是这么久" % revoke))

    stats = {"workers": len(workers),
             "read_write": sum(1 for w in workers
                               if isinstance(w, dict)
                               and str(w.get("creds", "")).lower() == "read_write"),
             "auto_merge": sum(1 for w in workers
                               if isinstance(w, dict)
                               and str(w.get("merge", "")).lower() == "auto"),
             "no_sandbox": sum(1 for w in workers
                               if isinstance(w, dict)
                               and str(w.get("sandbox", "")).lower() == "none")}
    return fails, warns, stats


SELF_CASES = [
    ("只读 + 沙箱", {"workers": [
        {"id": "chief", "sandbox": "container", "creds": "read_only", "merge": "none",
         "kill_switch": True, "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}],
        "shared_keys": [{"name": "ANTHROPIC_API_KEY", "scope": "read_only",
                         "owner": "chief", "revoke_minutes": 2}]}, "PASS"),
    ("共享机器写权限", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_write", "merge": "human",
         "kill_switch": True, "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}]}, "FAIL"),
    ("布尔写成字符串", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_write", "merge": "none",
         "kill_switch": "true", "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}]}, "FAIL"),
    ("漏填 shared_machine", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_write", "merge": "human",
         "kill_switch": True, "network": "scoped", "blast_ceiling": "RED"}]}, "FAIL"),
    ("自动合并 + 写权限", {"workers": [
        {"id": "m", "sandbox": "container", "creds": "read_write", "merge": "auto",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "GREEN"}]}, "FAIL"),
    ("key 缺撤回时间", {"workers": [
        {"id": "chief", "sandbox": "container", "creds": "read_only", "merge": "none",
         "kill_switch": True, "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}],
        "shared_keys": [{"name": "ANTHROPIC_API_KEY", "scope": "read_only"}]}, "FAIL"),
    ("没有 kill switch", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_only", "merge": "human",
         "kill_switch": False, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "RED"}]}, "FAIL"),
    ("自动合并但没有上限", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_only", "merge": "auto",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "none"}]}, "FAIL"),
    ("自动合并无沙箱", {"workers": [
        {"id": "m", "sandbox": "none", "creds": "none", "merge": "auto",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "GREEN"}]}, "FAIL"),
    ("自动合并只对 GREEN", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_only", "merge": "auto",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "green"}]}, "PASS"),
    ("写权限 + 出网", {"workers": [
        {"id": "coder", "sandbox": "container", "creds": "read_write", "merge": "human",
         "kill_switch": True, "shared_machine": False, "network": "open",
         "blast_ceiling": "RED"}]}, "FAIL"),
    ("无沙箱有凭据", {"workers": [
        {"id": "coder", "sandbox": "none", "creds": "read_only", "merge": "human",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "RED"}]}, "FAIL"),
    ("共享写权限 key", {"workers": [
        {"id": "chief", "sandbox": "container", "creds": "read_only", "merge": "none",
         "kill_switch": True, "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}],
        "shared_keys": [{"name": "OPENAI_API_KEY", "scope": "read_write",
                         "revoke_minutes": 30}]}, "FAIL"),
    ("key 只写字符串", {"workers": [
        {"id": "chief", "sandbox": "container", "creds": "read_only", "merge": "none",
         "kill_switch": True, "shared_machine": True, "network": "scoped",
         "blast_ceiling": "RED"}],
        "shared_keys": ["ANTHROPIC_API_KEY"]}, "FAIL"),
    ("非法取值", {"workers": [
        {"id": "coder", "sandbox": "docker", "creds": "root", "merge": "auto",
         "kill_switch": True, "shared_machine": False, "network": "scoped",
         "blast_ceiling": "GREY"}]}, "FAIL"),
    ("空 workers", {"workers": []}, "ERROR"),
    ("workers 不是数组", {"workers": {"id": "x"}}, "ERROR"),
]


def self_test():
    bad = 0
    for name, doc, expect in SELF_CASES:
        try:
            fails, warns, stats = check(doc)
            got = "FAIL" if fails else "PASS"
        except ValueError:
            got = "ERROR"
        ok = got == expect
        bad += 0 if ok else 1
        print("%s %-18s expect=%-5s got=%s" % ("ok  " if ok else "FAIL", name, expect, got))
    print("SELFTEST %s cases=%d" % ("PASS" if not bad else "FAIL", len(SELF_CASES)))
    return 0 if not bad else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("doc", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="有 FAIL 也返回 0")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()
    if not args.doc:
        ap.error("需要 isolation.json 路径")

    try:
        with open(args.doc, encoding="utf-8-sig") as fh:
            doc = json.load(fh)
    except OSError as exc:
        print("ERROR 读不到 %s：%s" % (args.doc, exc))
        return 2
    except json.JSONDecodeError as exc:
        print("ERROR %s 不是合法 JSON：%s" % (args.doc, exc))
        return 2

    try:
        fails, warns, stats = check(doc)
    except ValueError as exc:
        print("ERROR %s" % exc)
        return 2

    if args.json:
        print(json.dumps({
            "fails": [{"id": i, "code": c, "msg": m} for i, c, m in fails],
            "warns": [{"id": i, "code": c, "msg": m} for i, c, m in warns],
            "stats": stats}, ensure_ascii=False, indent=2))
    else:
        print("workers=%d  写权限=%d  自动合并=%d  无沙箱=%d"
              % (stats["workers"], stats["read_write"], stats["auto_merge"],
                 stats["no_sandbox"]))
        for i, c, m in fails:
            print("FAIL %-10s %s" % (i, m))
        for i, c, m in warns:
            print("WARN %-10s %s" % (i, m))
        if not fails:
            print("PASS 环境边界没有明显缺口")
    if fails and not args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
