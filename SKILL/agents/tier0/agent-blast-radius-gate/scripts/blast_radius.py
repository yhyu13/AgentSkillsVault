#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""给一个改动算爆破半径档位，并推出它需要的审查深度与 proof。

    python blast_radius.py change.json
    python blast_radius.py change.json --json
    python blast_radius.py change.json --policy review-policy.json
    python blast_radius.py --git HEAD~1..HEAD --proof "pytest -q -> 12 passed"
    python blast_radius.py --check-card change.json
    python blast_radius.py change.json --allow src/styles/tokens.css
    python blast_radius.py --self-test

输入是一张改动卡（见 templates/change-card.md）：

    {"id": "PR-1234",
     "files": [{"path": "src/app/cart.tsx", "added": 40, "removed": 12}],
     "flags": {"payment": false, "auth": false, "data_delete": false,
               "migration": false, "public_api": false, "dependency": false},
     "tests_changed": false,
     "proof": "pytest tests/test_cart.py -q -> 8 passed; fuzz 180s / 0 fail",
     "rollback": "revert src/app/cart.tsx；无迁移",
     "allow_red": [{"glob": "src/styles/tokens.css", "reason": "design token 不是凭据"}]}

四条硬规则在代码里是短路，不是文案：

* `flags` 里 payment / auth / data_delete（以及策略里的 `always_red`）任一为真 → RED，不参与求和。
* 敏感路径命中 → RED。误伤只能用 `allow_red` **精确路径**逐条豁免，不接受通配符，最多 3 条。
* `proof` 缺失/过短/不含结果 → RED；`rollback` 缺失 → RED。
* 每项 `files` 必须写 `added` / `removed`：省略行数等于静默降档，直接判输入不可用。

退出码：

    0  算出来了，且不是 RED；或 `--check-card` 一致
    1  RED（方便接在合并脚本前；`--strict` 让 RED 也返回 0）
    2  输入不可用（文件不存在、JSON 坏、未知 flag、缺 added/removed、策略文件不合法）
    3  `--check-card`：卡上的 band/review/score 与重算不一致（或卡上没写全）
"""
import argparse
import fnmatch
import json
import os
import datetime
import posixpath
import re
import subprocess
import sys

RED_PATHS = [
    "*auth*", "*login*", "*session*", "*password*", "*token*", "*credential*",
    "*payment*", "*pricing*", "*billing*", "*invoice*", "*checkout*", "*refund*",
    "*/pay/*", "*admin*", "*permission*", "*role*", "*jwt*", "*crypto*", "*iam*",
    "*signing*", "*gpg*", "*kms*",
    "*migration*", "*migrations*", "*schema.sql", "*db/schema*",
    "*.env", ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
    "*terraform*", "*.tf", "*k8s*", "*helm*", "*infra*",
    "*.github/workflows/*", "*.github/actions/*", "*.github/*",
    "*bitrise*", "*.drone.y*ml", "*codemagic*", "*appveyor*", "*.travis.y*ml",
    "*gitlab-ci*", "*.gitlab/*", "*jenkinsfile*",
    "*circleci*", "*azure-pipelines*", "*cloudbuild*", "*ansible*",
    "*charts/*", "*serverless*", "*pulumi*", "*nomad*",
    "*dockerfile*", "*containerfile*", "*docker-compose*", "*compose*.y*ml",
    "*procfile*", "*kustomiz*", "*bitbucket-pipelines*", "*.buildkite/*",
    "*alembic/*", "*/migrate/*",
    "*secret*", ".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx",
    ".npmrc", ".netrc", ".pypirc", ".htpasswd", "*id_rsa", "*id_ed25519",
    "*.kdbx", "*kubeconfig*", "*.jks", "*.keystore",
    "*deploy*", "*release*",
]

# 文档/测试。不要放 *.txt —— requirements.txt 是依赖清单（2026-11-21 评审抓到的 P0）。
GREEN_PATHS = [
    "*.md", "*.mdx", "*.markdown", "*.rst", "*.adoc", "*.txt",
    "docs/*", "*/docs/*", "README*", "CHANGELOG*",
    "*.rst", "*.adoc", "*/tests/*", "tests/*", "*_test.go",
    "test_*.py", "*.test.*", "*.spec.*", "*/__tests__/*",
]
# 纯文档：改了它不会让服务挂掉，也不参与敏感路径判定
DOC_ONLY = ["*.md", "*.mdx", "*.markdown", "*.rst", "*.adoc"]
TEST_PATHS = ["*/tests/*", "tests/*", "*.test.*", "*.spec.*", "*.cy.ts",
              "*_test.go", "test_*.py", "*/__tests__/*",
              "*/test/*", "spec/*", "*/spec/*", "*_spec.rb", "*_test.exs",
              "*Test.java", "*Test.kt", "*Tests.java", "*Spec.scala", "*Tests.swift"]

CODE_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java",
            ".kt", ".rb", ".php", ".cs", ".swift", ".mjs", ".cjs", ".sql",
            ".sh", ".ps1", ".c", ".cc", ".cpp", ".h", ".hpp", ".vue", ".svelte",
            ".html", ".css", ".scss", ".dart", ".scala", ".lua", ".ex", ".exs")

DEP_FILES = [
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
    "pyproject.toml", "requirements.txt", "poetry.lock", "go.mod",
    "go.sum", "cargo.toml", "cargo.lock", "gemfile", "gemfile.lock",
    "pipfile", "pipfile.lock", "composer.json", "uv.lock", "bun.lockb",
    "build.gradle", "build.gradle.kts", "pom.xml",
]

# 这些词对应的命中不许用 allow_red / --allow 豁免，只能改代码。
# 刻意不含 token / role / admin：它们在真实仓里误伤太多（tokens.css、roles 页面），
# 靠精确路径豁免就能处理；而 auth / payment / login / jwt 这类不能靠豁免。
# 不许豁免：按「命中的模式」判，而不是从路径反推词——否则 payments/、authService、app/(auth)
# 这些真实写法都会漏网。
# 结构性风险：命中就一律不许豁免（与路径里的词无关）
STRUCTURAL_PATTERNS = {
    "*.github/workflows/*", "*.github/actions/*", "*.github/*",
    "*bitrise*", "*.drone.y*ml", "*codemagic*", "*appveyor*", "*.travis.y*ml",
    ".npmrc", ".netrc", ".pypirc", ".htpasswd", "*id_rsa", "*id_ed25519",
    "*.kdbx", "*kubeconfig*", "*.jks", "*.keystore", "*.github/actions/*", "*.github/*",
    "*bitrise*", "*.drone.y*ml", "*codemagic*", "*appveyor*", "*.travis.y*ml",
    "*gitlab-ci*", "*.gitlab/*", "*jenkinsfile*",
    "*circleci*", "*azure-pipelines*", "*cloudbuild*", "*ansible*",
    "*charts/*", "*serverless*", "*pulumi*", "*nomad*",
    "*.env", ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
    "*terraform*", "*.tf", "*k8s*", "*helm*", "*infra*",
    "*dockerfile*", "*containerfile*", "*docker-compose*", "*compose*.y*ml",
    "*procfile*", "*kustomiz*", "*bitbucket-pipelines*", "*.buildkite/*",
    "*alembic/*", "*/migrate/*", "*deploy*", "*.env", "*.pem", "*.key",
    "*.p12", "*.pfx", "*/pay/*", "*schema.sql", "*db/schema*",
}

PROTECTED_WORDS = ("auth", "authentication", "login", "session", "password",
                   "payment", "pricing", "billing", "checkout", "invoice", "refund",
                   "credential", "credentials", "secret", "secrets", "iam", "jwt",
                   "crypto", "kms", "signing", "permission", "permissions")

RED_FLAGS = ("payment", "auth", "data_delete")
RISKY_FLAGS = (("migration", 40, "数据库迁移"),
               ("public_api", 30, "公共 API 签名"),
               ("dependency", 25, "依赖清单变更"))
KNOWN_FLAGS = set(RED_FLAGS) | {k for k, _, _ in RISKY_FLAGS}

SIZE_STEPS = [(80, 0), (200, 8), (600, 20)]
SIZE_MAX = 35
MIN_PROOF = 12
MIN_ROLLBACK = 8
MAX_ALLOW = 3
MAX_EXCEPT = 3
REVIEW_STRICTNESS = ("AI-L3", "AI-L2", "AI-L1", "HUMAN")   # 越靠后越严
# proof 要同时满足三条：有命令样 token、有数字或箭头、有结果词。
PROOF_NUMBER = re.compile(r"\d|->|→")
PROOF_RESULT = re.compile(r"passed|failed|\bfail\b|exit|通过|失败|全绿", re.I)
PROOF_CMD = re.compile(r"\b(pytest|vitest|jest|npm|pnpm|yarn|go test|cargo test|"
                       r"playwright|cypress|fuzz|make|lint|tsc|gradle|mvn|npx|"
                       r"bash|sh|node|python)\b", re.I)

BANDS = {
    "GREEN": {"review": "AI-L3", "auto_merge": True, "window_minutes": 60,
              "proof": "自动测试 + fuzz 全绿；开 PR，1 小时无人反对再合"},
    "YELLOW": {"review": "AI-L2", "auto_merge": False, "window_minutes": 0,
               "proof": "自动测试 + fuzz + 独立 reviewer agent 复核；人默认不看"},
    "RED": {"review": "HUMAN", "auto_merge": False, "window_minutes": 0,
            "proof": "人完整读 diff；不得自动合并"},
}
YELLOW_ESCALATE = {"review": "AI-L1",
                   "proof": "自动测试 + fuzz + 人读 diff 摘要与证据，人点合并"}


def norm(p):
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    p = posixpath.normpath(p).lstrip("/")      # docs/../src/auth 要塌成 src/auth
    return p.lower()


def hit(path, patterns):
    n = norm(path)
    for pat in patterns:
        p = pat.lower()
        while p.startswith("./"):
            p = p[2:]
        if fnmatch.fnmatch(n, p) or fnmatch.fnmatch(n, "*/" + p):
            return pat
        if p.startswith("*") and p.endswith("*") and p.strip("*") in n:
            return pat
    return ""


def is_code(path):
    return norm(path).endswith(CODE_EXT)


def is_dep(path):
    return os.path.basename(norm(path)) in DEP_FILES


def word_hit(path, word):
    """按词边界判，认复数与驼峰：`src/auth.ts`、`payments/`、`authService.ts`、`(auth)/`
    都算；`src/blog/author.ts`、`i18n/miami.ts` 不算。"""
    n = norm(path)
    n = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", path.replace("\\", "/")).lower()
    return bool(re.search(r"(^|[/_.\-(])%s(?:e?s)?([/_.\-)]|$)" % re.escape(word), n))


def is_non_exempt(path, pattern, structural=None):
    """这条命中能不能被 allow_red 豁免？结构性的、以及路径里真出现受保护词的，都不能。"""
    if pattern in (structural or STRUCTURAL_PATTERNS):
        return True
    core = pattern.strip("*").strip("/")
    for w in PROTECTED_WORDS:
        if w in core or core in w:
            if word_hit(path, w):
                return True
    return False


SECRET_DIRS = {".ssh", ".kube", "keys", "certs", "certificates", "secrets",
               "credentials", "keystore", ".gnupg"}
SECRET_NAME = re.compile(
    r"(?:^|[._-])keys?\.(?:json|ya?ml|toml|txt|env)$"
    r"|^(?:api|access|secret|signing|private)?[-_]?keys?\.(?:json|ya?ml|toml|txt|env)$"
    r"|(?:^|[._-])service[-_]?account[^/]*\.json$"
    r"|(?:^|[._-])private[-_]?key[^/]*"
    r"|^id_[a-z0-9_]+$|^authorized_keys$|^known_hosts$|^\.htpasswd$"
    r"|.*\.(?:p8|p12|pfx|jks|keystore|kdbx|ppk|ovpn|gpg)$", re.I)
I18N_DIRS = {"i18n", "locales", "locale", "lang", "langs", "messages", "translations"}


def secret_class(path):
    """返回敏感类别，空串表示不敏感。
    dotfile / secretdir：不可豁免；keyname：可以 allow_red（付不自动合并 + AI-L2 的代价）。
    """
    n = norm(path)
    base = os.path.basename(n)
    parts = set(n.split("/"))
    if parts & SECRET_DIRS or any(p.endswith("keys") for p in parts):
        return "secretdir"
    if base.startswith(".") and not hit(base, DOC_ONLY):
        return "dotfile"
    if SECRET_NAME.search(base):
        if parts & I18N_DIRS:
            return ""                   # locales/en/keys.json 是翻译键，不是凭据
        return "keyname"
    if "*kubeconfig*" in n or n.endswith("/.kube/config"):
        return "keyname"
    return ""


def is_secret_path(path):
    return bool(secret_class(path))


MIGRATION_EXT = (".sql", ".ddl", ".prisma")
MIGRATION_DIRS = {"migrations", "migration", "migrate", "alembic", "ddl",
                  "db", "sql", "schema", "schemas", "flyway", "liquibase"}


def is_migration_path(path):
    """迁移/DDL 按类判：`sql/0002_drop_tenant.sql` 这种目录+扩展名的写法不该靠关键词碰运气。
    仓库顶层 `scripts/` 下的 .sql 当分析脚本，不拦。"""
    n = norm(path)
    if n.endswith(MIGRATION_EXT) and n.split("/")[0] != "scripts":
        return True
    parts = set(n.split("/")[:-1])
    return bool(parts & MIGRATION_DIRS) and n.endswith(
        (".sql", ".ddl", ".prisma", ".xml", ".yaml", ".yml"))


def is_doc_or_test(path):
    if is_dep(path):
        return False
    return bool(hit(path, GREEN_PATHS))


def parse_flags(card):
    raw = card.get("flags") or {}
    if not isinstance(raw, dict):
        raise ValueError("flags 必须是对象")
    unknown = [k for k in raw if k not in KNOWN_FLAGS]
    if unknown:
        raise ValueError("未知 flag %s（认识的是 %s）：拼错的 flag 会静默降档"
                         % (", ".join(sorted(unknown)), ", ".join(sorted(KNOWN_FLAGS))))
    bad = [k for k, v in raw.items() if not isinstance(v, bool)]
    if bad:
        raise ValueError("flag %s 必须是 true/false，不是 %r："
                         "null/0 会被当成 false，等于把硬规则关掉"
                         % (", ".join(sorted(bad)), {k: raw[k] for k in bad}))
    return dict(raw)


def proof_ok(card):
    """proof = 命令 + 数 + 成功结果。失败痕迹只要出现一次就不合格，
    不依赖「数字紧跟 failed」这种写法。"""
    proof = card.get("proof")
    if not isinstance(proof, str) or len(proof.strip()) < MIN_PROOF:
        return False
    rest = re.sub(r"\d+\s*(?:个|项|条|例)?\s*(?:passed|通过|全绿)", " ", proof, flags=re.I)
    rest = re.sub(r"0\s*(?:个|项|条|例)?\s*(?:failed|失败)", " ", rest, flags=re.I)
    if re.search(r"failed|failing|失败|errors?|error[s]?\s*[:：]|"
                 r"exit\s*[\(\s]*(?:code|status)?\s*[:=]?\s*[1-9]\d*", rest, re.I):
        return False
    has_number = bool(PROOF_NUMBER.search(proof))
    has_success = bool(re.search(r"passed|通过|全绿|0\s*(?:failed|失败)", proof, re.I))
    has_cmd = bool(PROOF_CMD.search(proof))
    if has_number and has_success:
        return True
    return has_cmd and bool(re.search(r"exit\s*[\(\s]*(?:code|status)?\s*[:=]?\s*0(?![0-9])",
                                      proof, re.I))


ROLLBACK_HINT = re.compile(
    r"revert|roll\s?back|checkout|reset|restore|回滚|回退|回滚到|改回|恢复|切回|降级|下线|"
    r"关掉|关闭|删掉|删除|migration|迁移|redeploy|重新部署|toggle|feature\s?flag|开关", re.I)
ROLLBACK_TARGET = re.compile(
    r"(#[0-9]+)"
    r"|([0-9a-f]{7,40})"
    r"|(feature\s?flag\s+\S+|开关\s+\S+)"
    r"|(v?\d+\.\d+(?:\.\d+)?)", re.I)


def rollback_ok(card):
    """必须写清动作，并且指到一个具体对象：改动里的某个文件 / PR 号 / commit / 版本 / 「无迁移」。"""
    rb = card.get("rollback")
    if not isinstance(rb, str) or len(rb.strip()) < MIN_ROLLBACK:
        return False
    if not ROLLBACK_HINT.search(rb):
        return False
    low = rb.lower()
    files = [f for f in (card.get("files") or []) if isinstance(f, dict)]
    names = [os.path.basename(norm(f.get("path", ""))) for f in files]
    if any(n and n in low for n in names):
        return True
    code_like = [f for f in files
                 if is_code(f.get("path", "")) or is_dep(f.get("path", ""))
                 or hit(f.get("path", ""), ["*migration*"])]
    if re.search(r"无迁移|无数据|不需要迁移|no\s+migration", low) and not code_like:
        return True
    return bool(ROLLBACK_TARGET.search(rb))


def parse_files(card):
    files = card.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("card.files is empty: a change card needs at least one file")
    out = []
    for f in files:
        if not isinstance(f, dict) or not f.get("path"):
            raise ValueError("files 里每一项都要有 path")
        if not isinstance(f["path"], str):
            raise ValueError("files[].path 必须是字符串，不是 %r" % (f["path"],))
        for k in ("added", "removed"):
            if k not in f:
                raise ValueError("files 里的 %s 缺 %s：省略行数等于把改动算成 0 行，"
                                 "这是静默降档" % (f["path"], k))
            try:
                v = int(f[k])
            except (TypeError, ValueError):
                raise ValueError("files[%s].%s 必须是整数" % (f["path"], k))
            if v < 0:
                raise ValueError("files[%s].%s 不能是负数" % (f["path"], k))
        out.append({"path": f["path"],
                    "added": int(f["added"]), "removed": int(f["removed"])})
    return out


def check_policy(policy):
    """策略只能把门改严，不能改松。结构不对就报错，不含糊。"""
    if policy in (None, {}):
        return {}
    if not isinstance(policy, dict):
        raise ValueError("策略文件顶层必须是对象")
    known = {"bands", "always_red", "thresholds", "sensitive_paths",
             "_comment", "version"}
    unknown = [k for k in policy if k not in known]
    if unknown:
        raise ValueError("策略里有不认识的键 %s（只认 %s）：拼错的键会被静默忽略"
                         % (", ".join(sorted(unknown)), ", ".join(sorted(known))))
    raw_bands = policy.get("bands", {})
    if not isinstance(raw_bands, dict):
        raise ValueError("策略文件的 bands 必须是对象（不是数组）")
    for name, conf in (policy.get("bands") or {}).items():
        if not isinstance(conf, dict):
            raise ValueError("策略 bands.%s 必须是对象" % name)
        bad = [k for k in conf if k not in ("review", "auto_merge",
                                            "window_minutes", "proof")]
        if bad:
            raise ValueError("策略 bands.%s 里有不认识的键 %s"
                             % (name, ", ".join(sorted(bad))))
    bands = policy.get("bands") or {}
    if not isinstance(bands, dict):
        raise ValueError("策略文件的 bands 必须是对象（不是数组）")
    norm_bands = {}
    for name, conf in bands.items():
        key = str(name).upper()
        if key not in BANDS:
            raise ValueError("策略里出现未知档位 %r" % name)
        norm_bands[key] = conf
    bands = norm_bands
    for name, conf in bands.items():
        if not isinstance(conf, dict):
            raise ValueError("策略 bands.%s 必须是对象" % name)
        if "auto_merge" in conf and not isinstance(conf["auto_merge"], bool):
            raise ValueError("策略 bands.%s.auto_merge 必须是 true/false，不是 %r"
                             % (name, conf["auto_merge"]))
        if conf.get("auto_merge") and name != "GREEN":
            raise ValueError("策略把 %s 的 auto_merge 设成 true：自动合并只允许 GREEN" % name)
        if "review" in conf:
            if conf["review"] not in REVIEW_STRICTNESS:
                raise ValueError("策略 bands.%s.review=%r 不认识（要 %s）"
                                 % (name, conf["review"], "/".join(REVIEW_STRICTNESS)))
            if (REVIEW_STRICTNESS.index(conf["review"])
                    < REVIEW_STRICTNESS.index(BANDS[name]["review"])):
                raise ValueError("策略把 %s 的 review 改松了（%s → %s）：策略只能改严"
                                 % (name, BANDS[name]["review"], conf["review"]))
        if "window_minutes" in conf:
            try:
                mins = int(conf["window_minutes"])
            except (TypeError, ValueError):
                raise ValueError("策略 bands.%s.window_minutes 必须是整数" % name)
            if mins < 0:
                raise ValueError("策略 bands.%s.window_minutes 不能为负" % name)
            if name == "GREEN" and conf.get("auto_merge", BANDS["GREEN"]["auto_merge"]) and mins < 60:
                raise ValueError("策略把 GREEN 的自动合并窗口降到 %d 分钟："
                                 "窗口只能加长，不能缩短" % mins)
    th = policy.get("thresholds") or {}
    if not isinstance(th, dict):
        raise ValueError("策略 thresholds 必须是对象")
    bad_th = [k for k in th if k not in ("yellow", "red", "_comment")]
    if bad_th:
        raise ValueError("策略 thresholds 里有不认识的键 %s（只认 yellow / red）"
                         % ", ".join(sorted(bad_th)))
    for k, default in (("yellow", 25), ("red", 60)):
        if k in th:
            try:
                v = int(th[k])
            except (TypeError, ValueError):
                raise ValueError("策略 thresholds.%s 必须是整数" % k)
            # 阈值调低 = 更多改动落进更严的档；调高 = 更多改动落进 GREEN 自动合并
            if v > default:
                raise ValueError("策略 thresholds.%s=%d 比默认 %d 更松：只能往下调"
                                 % (k, v, default))
            if v < 1:
                raise ValueError("策略 thresholds.%s 必须是正整数" % k)
    if int(th.get("yellow", 25)) >= int(th.get("red", 60)):
        raise ValueError("策略 thresholds 要求 yellow < red（否则 YELLOW 档会被挤掉）")
    sp = policy.get("sensitive_paths") or {}
    if not isinstance(sp, dict):
        raise ValueError("策略 sensitive_paths 必须是对象")
    bad_sp = [k for k in sp if k not in ("add", "except", "_comment")]
    if bad_sp:
        raise ValueError("策略 sensitive_paths 里有不认识的键 %s（只认 add / except）"
                         % ", ".join(sorted(bad_sp)))
    adds = sp.get("add") or []
    if not isinstance(adds, list) or any(not isinstance(x, str) or not x for x in adds):
        raise ValueError("策略 sensitive_paths.add 必须是字符串数组")
    for item in adds:
        if any(ch in item for ch in "*?["):
            raise ValueError("sensitive_paths.add 不接受通配符：%r" % item)
    exc = sp.get("except") or []
    if not isinstance(exc, list):
        raise ValueError("策略 sensitive_paths.except 必须是数组")
    if len(exc) > MAX_EXCEPT:
        raise ValueError("sensitive_paths.except 最多 %d 条（现在 %d 条）：摘掉敏感模式是改松，"
                         "必须有上限" % (MAX_EXCEPT, len(exc)))
    for item in exc:
        if isinstance(item, str):
            raise ValueError("sensitive_paths.except 要写成 {\"pattern\": ..., \"reason\": ..., "
                             "\"recheck_by\": ...}，只写模式等于没说为什么摘")
        if not isinstance(item, dict) or not item.get("pattern"):
            raise ValueError("sensitive_paths.except 每项都要有 pattern 和 reason")
        if item["pattern"] in STRUCTURAL_PATTERNS:
            raise ValueError("sensitive_paths.except 不能摘结构性模式 %r：CI、部署、基础设施、"
                             "支付路径只能改代码" % item["pattern"])
        if any(x in item["pattern"] for x in PROTECTED_WORDS):
            raise ValueError("sensitive_paths.except 不能摘 %r：认证/支付/登录/密钥类的命中"
                             "只能改代码，不能靠策略放宽" % item["pattern"])
        if not item.get("path"):
            raise ValueError("sensitive_paths.except[%s] 必须写 path：摘的是"
                             "「这个模式在这一条路径上的误伤」，不是整条模式"
                             % item["pattern"])
        if any(ch in str(item["path"]) for ch in "*?["):
            raise ValueError("sensitive_paths.except[%s].path 必须是精确路径"
                             % item["pattern"])
        if item["pattern"] not in RED_PATHS:
            raise ValueError("sensitive_paths.except 的 %r 不在 RED_PATHS 里：摘一条不存在的模式"
                             "等于什么都没做" % item["pattern"])
        if len(str(item.get("reason") or "")) < 8:
            raise ValueError("sensitive_paths.except[%s] 的 reason 至少 8 个字"
                             % item["pattern"])
        rb_day = str(item.get("recheck_by") or "")
        try:
            d = datetime.date.fromisoformat(rb_day)
        except ValueError:
            raise ValueError("sensitive_paths.except[%s] 必须给合法的 recheck_by（YYYY-MM-DD）："
                             "摘模式是改松，一定要有复查" % item["pattern"])
        today = datetime.date.today()
        if d <= today:
            raise ValueError("sensitive_paths.except[%s] 的 recheck_by=%s 已到期：复查后重写"
                             % (item["pattern"], rb_day))
        if (d - today).days > 180:
            raise ValueError("sensitive_paths.except[%s] 的 recheck_by=%s 超过 180 天："
                             "摘敏感模式不能一次摘到明年" % (item["pattern"], rb_day))
    always = policy.get("always_red") or []
    if not isinstance(always, list) or any(x not in KNOWN_FLAGS for x in always):
        raise ValueError("策略里 always_red 只能是 %s 里的 flag" % ", ".join(sorted(KNOWN_FLAGS)))
    norm = dict(policy)
    norm["bands"] = bands
    return norm


def score_change(card, policy=None):
    """Pure function: same card (+policy) -> same answer."""
    files = parse_files(card)
    flags = parse_flags(card)
    policy = check_policy(policy)
    always_red = set(policy.get("always_red") or [])

    sp = (policy or {}).get("sensitive_paths") or {}
    extra_sensitive = [p for p in sp.get("add") or []]
    removed = [(str(x["pattern"]), str(x["reason"]), norm(str(x["path"])))
               for x in sp.get("except") or []]
    extra_sensitive = [p + "*" if p.endswith("/") else p for p in extra_sensitive]
    effective_red = list(RED_PATHS + extra_sensitive)
    structural = STRUCTURAL_PATTERNS | set(extra_sensitive)

    allowed = []
    raw_allow = card.get("allow_red") or []
    if not isinstance(raw_allow, list):
        raise ValueError("allow_red 必须是数组")
    if len(raw_allow) > MAX_ALLOW:
        raise ValueError("allow_red 最多 %d 条（现在 %d 条）：豁免一多，门就没了"
                         % (MAX_ALLOW, len(raw_allow)))
    for a in raw_allow:
        if not isinstance(a, dict) or not a.get("glob"):
            raise ValueError("allow_red 每项都要有 glob 和 reason")
        if any(ch in str(a["glob"]) for ch in "*?["):
            raise ValueError("allow_red 只接受精确路径，不接受通配符：%r" % a["glob"])
        if len(str(a.get("reason") or "")) < 8:
            raise ValueError("allow_red[%s] 的 reason 至少要 8 个字" % a["glob"])
        allowed.append((str(a["glob"]), str(a["reason"])))

    reasons, red_hits, allowed_hits, except_hits = [], [], [], []
    base = 0            # 体量分：文档/测试封顶只作用于这一块
    extra = 0           # 语义分：缺测试、依赖、迁移、公共接口
    green_only = True

    for f in files:
        path = f["path"]
        if not is_doc_or_test(path):
            green_only = False
        # 纯文档（*.md / docs/）不参与敏感路径；测试文件要参与——
        # 把 src/payment/__tests__ 里的断言改成绿，是最便宜的洗绿方式。
        if hit(path, DOC_ONLY):
            continue
        ex_hit = ""
        for pat, why, only in removed:
            if norm(path) == only and hit(path, [pat]):
                ex_hit = pat
                except_hits.append((path, pat, why))
                break
        if ex_hit and is_non_exempt(path, ex_hit, structural):
            ex_hit = ""          # 结构性 / 受保护词的命中，except 也不管用
        # 不 continue：同一文件可能还命中别的模式
        r = hit(path, effective_red)
        if r and ex_hit and r == ex_hit:
            r = ""
        # 两条例外要在输出里留痕，不能静默放行
        _base = os.path.basename(norm(path))
        _parts = set(norm(path).split("/"))
        if SECRET_NAME.search(_base) and _parts & I18N_DIRS:
            reasons.append("例外：%s 在翻译键目录里，按普通文件处理（不放行 dotfile / 凭据目录）"
                           % path)
        if norm(path).endswith(MIGRATION_EXT) and norm(path).split("/")[0] == "scripts":
            reasons.append("例外：%s 在顶层 scripts/ 下，按分析脚本处理" % path)
        cls = secret_class(path)
        if not r and cls:
            r = "<%s>" % cls
        if not r and is_migration_path(path):
            r = "<migration-ddl>"
        if not r:
            continue
        matched = [p for p in effective_red if hit(path, [p])]
        if r in ("<dotfile>", "<secretdir>")                 or any(is_non_exempt(path, p, structural) for p in matched):
            red_hits.append((path, r))       # 受保护范围：豁免无效
            continue
        exact = next((why for g, why in allowed if norm(path) == norm(g)), "")
        if exact:
            allowed_hits.append((path, r, exact))
        else:
            red_hits.append((path, r))

    short = []
    if red_hits:
        short.append("敏感路径 %d 处（%s）" % (len(red_hits), red_hits[0][1]))
    for k in RED_FLAGS:
        if flags.get(k):
            short.append("flag %s" % k)
    for k in sorted(always_red):
        if flags.get(k):
            short.append("策略 always_red: %s" % k)
    if not proof_ok(card):
        short.append("缺 proof（要 ≥%d 字符且带结果）" % MIN_PROOF)
    if not rollback_ok(card):
        short.append("缺 rollback（要 ≥%d 字符）" % MIN_ROLLBACK)

    lines = sum(f["added"] + f["removed"] for f in files)
    size_pts = SIZE_MAX
    for limit, pts in SIZE_STEPS:
        if lines <= limit:
            size_pts = pts
            break
    if size_pts:
        base += size_pts
        reasons.append("改动 %d 行 +%d" % (lines, size_pts))

    if len(files) > 25:
        base += 15
        reasons.append("%d 个文件 +15" % len(files))
    elif len(files) > 10:
        base += 8
        reasons.append("%d 个文件 +8" % len(files))

    tops = {norm(f["path"]).split("/")[0] for f in files if "/" in norm(f["path"])}
    if len(tops) >= 3:
        base += 7
        reasons.append("跨 %d 个顶层目录 +7" % len(tops))

    code_files = [f["path"] for f in files
                  if is_code(f["path"]) and not hit(f["path"], TEST_PATHS)]
    raw_tests = card.get("tests_changed", False)
    if not isinstance(raw_tests, bool):
        raise ValueError("tests_changed 必须是 true/false，不是 %r" % (raw_tests,))
    tests_changed = raw_tests
    test_files = [f["path"] for f in files if hit(f["path"], TEST_PATHS)]
    if tests_changed and code_files and not test_files:
        reasons.append("声称改了测试，但 files 里没有测试文件：按未改测试算")
        tests_changed = False
    if code_files and not tests_changed:
        extra += 10
        reasons.append("改了 %d 个代码文件但没有测试变更 +10" % len(code_files))

    dep = [f["path"] for f in files if is_dep(f["path"])]
    for key, pts, label in RISKY_FLAGS:
        if flags.get(key) or (key == "dependency" and dep):
            extra += pts
            reasons.append("%s +%d" % (label, pts))

    if green_only:
        base = min(base, 20)
        reasons.append("整份改动只有文档/测试，体量分封顶 20（语义分照算）")
    score = min(base + extra, 100)
    th = (policy or {}).get("thresholds") or {}
    yellow_at = int(th.get("yellow", 25))
    red_at = int(th.get("red", 60))

    # 体量单调性：单文件巨型改动不该停在「人默认不看」
    code_lines = sum(f["added"] + f["removed"] for f in files
                     if is_code(f["path"]) and not hit(f["path"], TEST_PATHS)
                     and not is_doc_or_test(f["path"]))
    big = ""
    # 删测试没有「行数下限」：删 45 行断言和删 150 行是同一种洗绿，都要拦
    def looks_like_test(path):
        base = os.path.basename(norm(path))
        return bool(hit(path, TEST_PATHS)) or bool(
            re.search(r"(test|spec)", base) and is_code(path))

    dropped_tests = [f for f in files
                     if looks_like_test(f["path"]) and f["removed"] > f["added"]]
    net_del = [f for f in files if f["removed"] > f["added"] and f["removed"] > 50]
    drop = dropped_tests + [f for f in net_del if f not in dropped_tests]
    if dropped_tests:
        big = "删了 %d 个测试文件（%s）：至少 YELLOW，且不自动合并" % (
            len(dropped_tests), dropped_tests[0]["path"])
    elif drop:
        big = "%d 个文件整份删除（%s）：至少 YELLOW，且不自动合并" % (
            len(drop), drop[0]["path"])
    if code_lines > 4000:
        big = "代码改动 %d 行（>4000）：按 RED 处理" % code_lines
    elif code_lines > 2000:
        big = "代码改动 %d 行（>2000）：至少 YELLOW" % code_lines

    if short:
        band = "RED"
        reasons = ["短路：" + "；".join(short)] + reasons
    elif score >= red_at:
        band = "RED"
    elif score >= yellow_at:
        band = "YELLOW"
    else:
        band = "GREEN"
    if big:
        reasons.append(big)
        if code_lines > 4000:
            band = "RED"
        elif band == "GREEN":
            band = "YELLOW"
    if drop:
        conf_force_no_auto = True
    else:
        conf_force_no_auto = False

    conf = dict(BANDS[band])
    pbands = (policy or {}).get("bands") or {}
    pconf = pbands.get(band) or pbands.get(band.lower()) or {}
    for key in ("review", "proof"):
        if key in pconf:
            conf[key] = pconf[key]
    if "window_minutes" in pconf:
        conf["window_minutes"] = int(pconf["window_minutes"])
    if "auto_merge" in pconf:
        conf["auto_merge"] = bool(conf["auto_merge"] and pconf["auto_merge"])
    if band == "RED":
        # 策略只能更严：RED 永远不许自动合并，永远要有完整人审
        conf["auto_merge"], conf["review"] = False, "HUMAN"
    if band == "YELLOW" and (dep or any(flags.get(k) for k in
                                        ("public_api", "migration", "dependency"))):
        if (REVIEW_STRICTNESS.index(YELLOW_ESCALATE["review"])
                > REVIEW_STRICTNESS.index(conf["review"])):
            conf["review"] = YELLOW_ESCALATE["review"]
        conf["proof"] = YELLOW_ESCALATE["proof"]
        conf["auto_merge"] = False
    if except_hits:
        reasons.insert(0, "本卡有 %d 个文件落在被策略摘掉的敏感模式里：不自动合并，至少 AI-L2"
                       % len(except_hits))
        conf["auto_merge"] = False
        if REVIEW_STRICTNESS.index(conf["review"]) < REVIEW_STRICTNESS.index("AI-L2"):
            conf["review"] = "AI-L2"
    if conf_force_no_auto:
        conf["auto_merge"] = False
    if REVIEW_STRICTNESS.index(conf["review"]) > REVIEW_STRICTNESS.index("AI-L3"):
        conf["auto_merge"] = False        # 要求人读，就不许自动合并
    if allowed_hits:
        conf["auto_merge"] = False
        if REVIEW_STRICTNESS.index(conf["review"]) < REVIEW_STRICTNESS.index("AI-L2"):
            conf["review"] = "AI-L2"
        reasons.insert(0, "本卡用了 %d 条 allow_red 豁免：不自动合并，至少 AI-L2"
                       % len(allowed_hits))

    return {
        "id": card.get("id", ""),
        "score": score,
        "band": band,
        "review": conf["review"],
        "auto_merge": conf["auto_merge"],
        "window_minutes": conf["window_minutes"],
        "proof": conf["proof"],
        "proof_present": proof_ok(card),
        "rollback_present": rollback_ok(card),
        "short_circuit": short,
        "reasons": reasons or ["没有命中任何加项：小改动，按 GREEN 处理"],
        "allowed_red": [{"path": p, "pattern": r, "reason": w} for p, r, w in allowed_hits],
        "removed_sensitive": [{"path": p, "pattern": r, "reason": w} for p, r, w in except_hits],
        "lines": lines,
        "files": len(files),
    }


def expand_rename(path):
    """git numstat 把 src/{auth => shared}/guard.ts 写成一行。两条路径都要判：
    把认证代码搬出 auth 目录，也是认证改动。"""
    if "{" not in path or "=>" not in path or "}" not in path:
        return [path]
    pre, rest = path.split("{", 1)
    mid, post = rest.split("}", 1)
    if "=>" not in mid:
        return [path]
    old, new = [s.strip() for s in mid.split("=>", 1)]
    return [pre + old + post, pre + new + post]


def parse_git(rev):
    try:
        out = subprocess.run(["git", "diff", "--numstat", rev],
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ValueError("跑不了 git：%s" % exc)
    if out.returncode != 0:
        raise ValueError("git diff %s 失败：%s" % (rev, (out.stderr or "").strip()[:200]))
    files = []
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add, rem, path = parts[0], parts[1], parts[2]
        for p in expand_rename(path):
            files.append({"path": p,
                          "added": int(add) if add.isdigit() else 0,
                          "removed": int(rem) if rem.isdigit() else 0})
    return {"id": rev, "files": files,
            "proof": "git numstat 只给出文件清单：band 需要 proof，请用 --proof 传"}


BASE_CARD = {"proof": "pytest -q -> 12 passed", "rollback": "revert 本 PR #123；无迁移"}


def card(**kw):
    d = dict(BASE_CARD)
    d.update(kw)
    return d


BIG_CARD = {"files": [{"path": "src/core/huge.ts", "added": 2400, "removed": 0},
                      {"path": "tests/huge.spec.ts", "added": 10, "removed": 0}],
            "tests_changed": True, "proof": "vitest run huge -> 9 passed",
            "rollback": "revert src/core/huge.ts"}

SELF_CASES = [
    ("只改文档", card(files=[{"path": "README.md", "added": 30, "removed": 2}]),
     "GREEN", "AI-L3"),
    ("改认证中间件", card(files=[{"path": "src/auth/session.ts", "added": 40, "removed": 12}]),
     "RED", "HUMAN"),
    ("加一个迁移", card(files=[{"path": "migrations/0007_add_team.sql", "added": 20, "removed": 0}],
                   flags={"migration": True}), "RED", "HUMAN"),
    ("加依赖", card(files=[{"path": "package.json", "added": 3, "removed": 1}],
                 flags={"dependency": True}), "YELLOW", "AI-L1"),
    ("requirements.txt 加依赖", card(files=[{"path": "requirements.txt", "added": 3, "removed": 1}]),
     "YELLOW", "AI-L1"),
    ("业务改动无测试", card(files=[{"path": "src/app/cart.tsx", "added": 180, "removed": 60}]),
     "YELLOW", "AI-L2"),
    ("业务改动带测试", card(files=[{"path": "src/app/cart.tsx", "added": 180, "removed": 60},
                             {"path": "tests/cart.spec.ts", "added": 40, "removed": 0}],
                     tests_changed=True), "GREEN", "AI-L3"),
    ("CI 配置", card(files=[{"path": ".github/workflows/ci.yml", "added": 5, "removed": 0}]),
     "RED", "HUMAN"),
    ("大小写路径", card(files=[{"path": "SRC/Auth/Login.TS", "added": 2, "removed": 0}]),
     "RED", "HUMAN"),
    ("删数据（带测试）", card(files=[{"path": "scripts/purge.py", "added": 5, "removed": 0}],
                       flags={"data_delete": True}, tests_changed=True), "RED", "HUMAN"),
    ("付款（无敏感路径）", card(files=[{"path": "src/lib/fees.ts", "added": 4, "removed": 0}],
                       flags={"payment": True}, tests_changed=True), "RED", "HUMAN"),
    ("缺 proof", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                    tests_changed=True, proof=""), "RED", "HUMAN"),
    ("proof 只有自称", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                        tests_changed=True, proof="tested by me"), "RED", "HUMAN"),
    ("proof 里有失败数", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                          tests_changed=True,
                          proof="pytest -q -> 3 failed"), "RED", "HUMAN"),
    ("失败数换序", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                    tests_changed=True,
                    proof="pytest -q failed: 3"), "RED", "HUMAN"),
    ("失败数带量词", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                        tests_changed=True,
                        proof="pytest -q -> 312 passed，3 个失败"), "RED", "HUMAN"),
    ("exit(1)", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                  tests_changed=True,
                  proof="vitest run -> 12 passed; exit(1)"), "RED", "HUMAN"),
    ("exit code 1", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                      tests_changed=True,
                      proof="vitest run -> 1 passed; exit code 1"), "RED", "HUMAN"),
    ("proof 是自述句", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                       tests_changed=True,
                       proof="我把所有改动都看过一遍了"), "RED", "HUMAN"),
    ("rollback 只有填充词", card(files=[{"path": "src/app/cart.tsx", "added": 12, "removed": 0}],
                          tests_changed=True, rollback="revert 一下，无迁移"), "RED", "HUMAN"),
    ("缺 rollback", card(files=[{"path": "docs/x.md", "added": 5, "removed": 0}],
                     rollback=""), "RED", "HUMAN"),
    ("超大重构", card(files=[{"path": "src/q%02d/mod.ts" % i, "added": 40, "removed": 0}
                         for i in range(30)]), "RED", "HUMAN"),
    ("公共 API 小改", card(files=[{"path": "src/api/index.ts", "added": 6, "removed": 0},
                            {"path": "tests/api.test.ts", "added": 12, "removed": 0}],
                     tests_changed=True, flags={"public_api": True}), "YELLOW", "AI-L1"),
    ("未知路径小改", card(files=[{"path": "src/xyz.tsx", "added": 20, "removed": 0},
                            {"path": "tests/xyz.test.tsx", "added": 9, "removed": 0}],
                     tests_changed=True), "GREEN", "AI-L3"),
    ("单文件 2400 行", BIG_CARD, "YELLOW", "AI-L2"),
    ("只有测试", card(files=[{"path": "tests/e2e/onboarding.spec.ts", "added": 900, "removed": 0}]),
     "GREEN", "AI-L3"),
    ("敏感区域的测试", card(files=[{"path": "src/payment/__tests__/checkout.spec.ts",
                              "added": 40, "removed": 0}], tests_changed=True),
     "RED", "HUMAN"),
    ("文档名里有敏感词", card(files=[{"path": "docs/payment-policy.md", "added": 40, "removed": 0}]),
     "GREEN", "AI-L3"),
    ("文档里写了迁移", card(files=[{"path": "docs/adr/0007-rollout.md", "added": 40, "removed": 0}],
                      flags={"migration": True}), "YELLOW", "AI-L1"),
    ("复数支付目录不许豁免", card(files=[{"path": "src/payments/charge.ts", "added": 9, "removed": 2}],
                             tests_changed=True,
                             allow_red=[{"glob": "src/payments/charge.ts",
                                         "reason": "只加了日志埋点而已"}]), "RED", "HUMAN"),
    ("驼峰 auth 不许豁免", card(files=[{"path": "src/authService.ts", "added": 9, "removed": 2}],
                           tests_changed=True,
                           allow_red=[{"glob": "src/authService.ts",
                                       "reason": "只加了日志埋点而已"}]), "RED", "HUMAN"),
    ("误伤的 author.ts 可豁免", card(files=[{"path": "src/blog/author.ts", "added": 9, "removed": 2}],
                             tests_changed=True,
                             allow_red=[{"glob": "src/blog/author.ts",
                                         "reason": "这是作者模块，不是认证"}]), "GREEN", "AI-L2"),
    ("非 GitHub CI", card(files=[{"path": ".gitlab-ci.yml", "added": 30, "removed": 2}],
                       proof="bash ci.sh -> 3 passed"), "RED", "HUMAN"),
    ("mdx 文档里的词", card(files=[{"path": "docs/authentication.mdx", "added": 40, "removed": 3}],
                       proof="npx markdown-link-check docs/ -> 0 failed"), "GREEN", "AI-L3"),
    ("基础设施不许豁免", card(files=[{"path": "admin/infra/main.tf", "added": 20, "removed": 4}],
                        allow_red=[{"glob": "admin/infra/main.tf",
                                    "reason": "只加了一个变量而已"}]), "RED", "HUMAN"),
    ("测试净删也算", card(files=[{"path": "tests/cart.spec.ts", "added": 1, "removed": 150}],
                      tests_changed=True), "YELLOW", "AI-L2"),
    ("删 45 行测试断言", card(files=[{"path": "tests/cart.spec.ts", "added": 5, "removed": 45}],
                          tests_changed=True), "YELLOW", "AI-L2"),
    ("npm 凭据", card(files=[{"path": ".npmrc", "added": 3, "removed": 0}],
                    proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("key 清单 json", card(files=[{"path": "config/api_keys.json", "added": 6, "removed": 0}],
                       proof="vitest run tests/config.spec.ts -> 7 passed"), "RED", "HUMAN"),
    ("服务账号 json", card(files=[{"path": "config/service_account.json", "added": 6, "removed": 0}],
                      proof="vitest run -> 7 passed"), "RED", "HUMAN"),
    ("aws key 清单", card(files=[{"path": "config/aws_keys.json", "added": 6, "removed": 0}],
                        proof="vitest run -> 7 passed"), "RED", "HUMAN"),
    ("firebase 服务账号", card(files=[{"path": "config/firebase-service-account.json",
                                "added": 6, "removed": 0}],
                          proof="vitest run -> 7 passed"), "RED", "HUMAN"),
    ("翻译键目录不算凭据", card(files=[{"path": "locales/en/keys.json", "added": 6, "removed": 0},
                                {"path": "tests/i18n.spec.ts", "added": 5, "removed": 0}],
                          tests_changed=True,
                          proof="vitest run tests/i18n.spec.ts -> 7 passed"), "GREEN", "AI-L3"),
    ("后端 scripts 里的 DDL", card(files=[{"path": "backend/scripts/0005_drop.sql",
                                   "added": 8, "removed": 1}],
                             proof="psql --dry-run -> 1 passed"), "RED", "HUMAN"),
    ("顶层 scripts 分析脚本", card(files=[{"path": "scripts/report.sql", "added": 8, "removed": 1}],
                             proof="psql -f scripts/report.sql -> 1 passed"), "GREEN", "AI-L3"),
    ("sql 目录 DDL", card(files=[{"path": "sql/0002_drop_tenant.sql", "added": 8, "removed": 1}],
                     proof="pytest tests/db.spec.ts -q -> 9 passed"), "RED", "HUMAN"),
    ("prisma schema", card(files=[{"path": "prisma/schema.prisma", "added": 8, "removed": 1}],
                       proof="prisma validate -> 1 passed"), "RED", "HUMAN"),
    ("ecdsa 私钥", card(files=[{"path": "keys/id_ecdsa", "added": 3, "removed": 0}],
                     proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("Apple 推送密钥", card(files=[{"path": "certs/AuthKey_9X2.p8", "added": 3, "removed": 0}],
                      proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("kube config", card(files=[{"path": "home/.kube/config", "added": 3, "removed": 0}],
                     proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("travis 配置", card(files=[{"path": ".travis.yml", "added": 6, "removed": 1}],
                    proof="bash ci.sh; exit 0"), "RED", "HUMAN"),
    ("appveyor 配置", card(files=[{"path": "appveyor.yml", "added": 6, "removed": 1}],
                      proof="bash ci.sh; exit 0"), "RED", "HUMAN"),
    ("ssh 私钥", card(files=[{"path": "keys/id_ed25519", "added": 3, "removed": 0}],
                   proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("github action", card(files=[{"path": ".github/actions/publish/action.yml",
                              "added": 12, "removed": 2}],
                       proof="bash ci.sh; exit 0"), "RED", "HUMAN"),
    ("生产环境变量文件", card(files=[{"path": ".env.production", "added": 4, "removed": 1}],
                          proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("证书文件", card(files=[{"path": "certs/apns.p12", "added": 4, "removed": 1}],
                  proof="pytest -q -> 12 passed"), "RED", "HUMAN"),
    ("auth 目录里的 README.sh", card(files=[{"path": "src/auth/README.sh", "added": 6, "removed": 2}],
                                proof="bash lint.sh; exit 0"), "RED", "HUMAN"),
    ("compose.override.yaml", card(files=[{"path": "compose.override.yaml", "added": 9, "removed": 2}],
                               proof="sh check.sh; exit 0"), "RED", "HUMAN"),
    ("Java 测试删 45 行", card(files=[{"path": "src/test/java/com/x/CartTest.java",
                                  "added": 5, "removed": 45}], tests_changed=True), "YELLOW", "AI-L2"),
    ("kustomize", card(files=[{"path": "deploy/kustomization.yaml", "added": 6, "removed": 1}],
                   proof="kubectl kustomize -> 3 passed"), "RED", "HUMAN"),
    ("buildkite", card(files=[{"path": ".buildkite/pipeline.yml", "added": 6, "removed": 1}],
                   proof="bash ci.sh; exit 0"), "RED", "HUMAN"),
    ("compose.yaml", card(files=[{"path": "compose.yaml", "added": 9, "removed": 2}],
                      proof="sh check.sh; exit 0"), "RED", "HUMAN"),
    ("删掉一个测试文件", card(files=[{"path": "tests/cart.spec.ts", "added": 0, "removed": 150}],
                        tests_changed=True), "YELLOW", "AI-L2"),
    ("豁免误伤的 token 文件", card(files=[{"path": "src/styles/tokens.css", "added": 6, "removed": 0}],
                           allow_red=[{"glob": "src/styles/tokens.css",
                                       "reason": "design token 表，不含凭据"}],
                           tests_changed=True), "GREEN", "AI-L2"),
]

BAD_CASES = [
    ("空改动", card(files=[])),
    ("拼错 flag", card(files=[{"path": "src/a.ts", "added": 5, "removed": 0}],
                    flags={"publicApi": True})),
    ("豁免没理由", card(files=[{"path": "src/auth/x.ts", "added": 5, "removed": 0}],
                   allow_red=[{"glob": "src/auth/x.ts", "reason": "短"}])),
    ("豁免用通配符", card(files=[{"path": "src/auth/x.ts", "added": 5, "removed": 0}],
                    allow_red=[{"glob": "src/*", "reason": "这批文件都看过了"}])),
    ("file 没 path", card(files=[{"added": 3, "removed": 0}])),
    ("file 缺行数", card(files=[{"path": "src/a.ts"}])),
    ("行数是负数", card(files=[{"path": "src/a.ts", "added": -3, "removed": 0}])),
    ("tests_changed 是字符串", card(files=[{"path": "src/a.ts", "added": 3, "removed": 0},
                                          {"path": "tests/a.spec.ts", "added": 3, "removed": 0}],
                              tests_changed="false")),
    ("path 不是字符串", card(files=[{"path": 5, "added": 3, "removed": 0}])),
    ("flag 写成 null", card(files=[{"path": "src/lib/fees.ts", "added": 3, "removed": 0}],
                         flags={"payment": None})),
]


def self_test():
    fails = 0
    for name, c, band, review in SELF_CASES:
        try:
            r = score_change(dict(c))
        except Exception as exc:                       # noqa: BLE001
            print("FAIL %-22s raised %s" % (name, exc))
            fails += 1
            continue
        ok = r["band"] == band and r["review"] == review
        print("%s %-22s band=%-6s review=%-6s score=%d reason=%s"
              % ("ok  " if ok else "FAIL", name, r["band"], r["review"], r["score"],
                 (r["reasons"][0][:40] if r["reasons"] else "")))
        fails += 0 if ok else 1
    try:
        check_policy({"bands": []})
        print("FAIL 数组形式的 bands 没有被拒绝")
        fails += 1
    except ValueError:
        print("ok   数组形式的 bands 被拒绝")
    for name, c in BAD_CASES:
        try:
            score_change(dict(c))
            print("FAIL %-22s 没有被拒绝" % name)
            fails += 1
        except ValueError as exc:
            print("ok   %-22s 被拒绝：%s" % (name, str(exc).split("：")[-1][:38]))
     # 策略只能更严：三处必须被拒绝
    for label, pol in (
            ("RED.auto_merge", {"bands": {"RED": {"auto_merge": True}}}),
            ("YELLOW.auto_merge", {"bands": {"YELLOW": {"auto_merge": True}}}),
            ("review 改松", {"bands": {"YELLOW": {"review": "AI-L3"}}}),
            ("阈值调高", {"thresholds": {"red": 90}}),
            ("摘模式没理由", {"sensitive_paths": {"except": ["*auth*"]}})):
        try:
            check_policy(pol)
            print("FAIL 松散策略没有被拒绝：%s" % label)
            fails += 1
        except ValueError:
            print("ok   松散策略被拒绝：%s" % label)
    # 阈值调低是更严，必须被接受
    try:
        check_policy({"thresholds": {"yellow": 10, "red": 40}})
        print("ok   阈值调低被接受（更严）")
    except ValueError as exc:
        print("FAIL 阈值调低被拒绝：%s" % exc)
        fails += 1
    print("SELFTEST %s cases=%d" % ("PASS" if not fails else "FAIL",
                                    len(SELF_CASES) + len(BAD_CASES) + 6))
    return 0 if not fails else 1


def load_json(path, what):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except OSError as exc:
        raise ValueError("读不到%s %s：%s" % (what, path, exc))
    except json.JSONDecodeError as exc:
        raise ValueError("%s %s 不是合法 JSON：%s" % (what, path, exc))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card", nargs="?")
    ap.add_argument("--git", default="")
    ap.add_argument("--proof", default="", help="--git 模式下没有 proof，用它补一句")
    ap.add_argument("--rollback", default="", help="--git 模式下没有 rollback，用它补一句")
    ap.add_argument("--policy", default="", help="templates/review-policy.json 这类文件")
    ap.add_argument("--allow", action="append", default=None,
                    help="豁免一个敏感路径（精确路径，可多次）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check-card", action="store_true", help="比对卡上的 band/score/review")
    ap.add_argument("--strict", action="store_true", help="RED 也返回 0")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        if args.card or args.git:
            print("ERROR --self-test 不接受改动卡：它只跑内置用例")
            return 2
        return self_test()
    if not args.card and not args.git:
        ap.error("需要 card 路径或 --git")

    try:
        if args.git:
            c = parse_git(args.git)
            c["proof"] = args.proof or c["proof"]
            # 不造 rollback：编一句能过长度校验的占位串，等于让硬规则 4 静默失效
            c["rollback"] = args.rollback
        else:
            c = load_json(args.card, "改动卡")
        if not isinstance(c, dict):
            raise ValueError("改动卡必须是一个 JSON 对象")
        if args.allow:
            c.setdefault("allow_red", [])
            c["allow_red"] = list(c["allow_red"]) + [
                {"glob": g, "reason": "命令行豁免，需在 PR 里复核"} for g in args.allow]
        policy = load_json(args.policy, "策略文件") if args.policy else {}
        r = score_change(c, policy)
    except ValueError as exc:
        print("ERROR %s" % exc)
        return 2

    if args.check_card:
        want = (c.get("band"), c.get("review"), c.get("score"))
        got = (r["band"], r["review"], r["score"])
        if "auto_merge" in c and not isinstance(c["auto_merge"], bool):
            print("MISMATCH 卡上的 auto_merge 必须是 true/false，不是 %r" % (c["auto_merge"],))
            return 3
        if "auto_merge" in c and c["auto_merge"] != r["auto_merge"]:
            print("MISMATCH 卡上 auto_merge=%s ≠ 重算 %s" % (c["auto_merge"], r["auto_merge"]))
            return 3
        if any(w is None for w in want):
            print("MISMATCH 卡上没写全 band/review/score，无法核对（实际 %s）" % (got,))
            return 3
        if want != got:
            print("MISMATCH 卡上 %s ≠ 重算 %s" % (want, got))
            return 3
        print("OK 卡上的 band/review/score 与重算一致：%s" % (got,))
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        # 一致不等于放行：RED 的卡返回 1，README/CI 都不会把它当绿灯
        return 1 if r["band"] == "RED" and not args.strict else 0

    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print("%s  %s" % (r["id"] or "change", "=" * 40))
        print("score  %d  band %s  review %s  auto_merge %s  window %s min  proof %s"
              % (r["score"], r["band"], r["review"], r["auto_merge"],
                 r["window_minutes"], "有" if r["proof_present"] else "缺"))
        print("proof  %s" % r["proof"])
        for line in r["reasons"]:
            print("  - %s" % line)
        for a in r["allowed_red"]:
            print("  豁免 %s（%s）：%s" % (a["path"], a["pattern"], a["reason"]))

    if r["band"] == "RED" and not args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
