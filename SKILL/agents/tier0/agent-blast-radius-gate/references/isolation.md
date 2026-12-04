# 环境与凭据边界

自主权的上限由环境决定。这条原则在原片里被引用成一句话：**给 agent 的自主权越大，
越不能指望它自查；控制必须住在环境里。**

## 一份最低配的隔离

| 项 | 最低要求 | 为什么 |
|---|---|---|
| 沙箱 | 容器或虚拟机，一个 worker 一个 | 出事时能整台扔掉，不用清理现场 |
| 上下文 | 每个 worker 自己的会话与记忆 | 共享上下文会让 A 的猜测变成 B 的事实 |
| kill switch | 每个 worker 一个，任何人能拉 | 停不下来的自动化不是自动化，是事故 |
| 凭据 | 只读优先；写权限按需、按范围 | 一把写权限 key 在这台机器上等于全员可用 |
| 出网 | 默认受限；要出网的单列 | 写权限 + 不受限出网 = 凭据和代码一起能出去 |
| 合并权 | 默认只能开 PR | 合并是最后一道门，先交给人 |

## 最容易被忽略的一条：共享机器 = 共享 key

在一台机器上给某个 CLI 登录了 key，这台机器上的**每个** bot 都能用它。原片里的提醒很直接：
如果在一台共享机器上用 API key 登录了某个编码 CLI，那台机器上的每个 bot 都能用这把 key。

所以 `env_isolation_check.py` 把 `creds=read_write` + `shared_machine=true` 判成 FAIL：
这不是风格问题，是把写权限发给了你没数的那些 worker。

## 共享 key 清单怎么用

`isolation.json` 里的 `shared_keys` 每条都要写成对象，只写一个字符串会被判 `E_KEY_SHAPE`：

```json
{"name": "ANTHROPIC_API_KEY", "scope": "read_only", "owner": "chief", "revoke_minutes": 2}
```

填了之后要能回答三个问题：

1. 这把 key 能写吗？（`scope=read_write` 直接 FAIL：写权限的 key 不共享）
2. 谁在用它？（`owner` 列不出来就说明权限是散的）
3. 它被撤回要多久？（`revoke_minutes` 超过 10 分钟就 WARN；没写直接 FAIL）

## 不通过时怎么改，而不是怎么解释

| FAIL | 修法 |
|---|---|
| `E_SHARED_KEY` | 把这把 key 换成只读，写操作走单独的 worker + 单独机器 |
| `E_NO_KILL` | 先给 kill switch 再接信号源；没有停机的自动化不要上线 |
| `E_MERGE_CEILING` | 把 `merge` 改回 `human`。**不要靠把 `blast_ceiling` 改成 GREEN 过门**——那只是换标签，不是加控制 |
| `E_MERGE_WRITE` | 自动合并的 worker 不该同时拿着写权限：合闸的手不能改代码 |
| `E_MISSING` | 字段漏填不算安全默认：`shared_machine` / `network` 必须写 |
| `E_NO_REVOKE` | 共享 key 必须写 `revoke_minutes`：答不出撤回时间就是没有撤回方案 |
| `E_OPEN_NET` | 出网加白名单；必须全开时把凭据降成只读 |
| `E_MERGE_NO_SANDBOX` | 自动合并的 worker 必须在容器或虚拟机里；宿主机上跑的只能是 `merge=none/human` |
| `E_NO_SANDBOX` | 有凭据就必须有沙箱，没有就降成 `creds=none` |
| `E_SHARED_WRITE_KEY` | 把这把 key 换成只读，或挪到单独的 worker / 单独的机器 |
| `E_KEY_SHAPE` | 把字符串写成对象：name / scope / owner / revoke_minutes |
| `E_BAD_TYPE` | 布尔字段写成了 `"true"` 字符串：改成 JSON 的 true |
| `E_BAD_SANDBOX` / `E_BAD_CREDS` / `E_BAD_MERGE` / `E_BAD_NETWORK` / `E_BAD_BLAST_CEILING` | 枚举值拼错：按 docstring 的取值表改 |
| `E_NO_ID` / `E_DUP_ID` | 每个 worker 一个唯一 id |

## 声明与实际的差距

这个检查器读的是**你说它是什么**，不是**它真的是什么**。三个它查不出来的情况：

- 声明 `read_only`，但那个 token 其实是管理员 token。
- 声明 `sandbox=container`，容器挂了宿主机的 docker socket。
- 声明 `kill_switch=true`，但那个开关只有创建它的人知道怎么按。

所以每季度至少一次，拿声明去和真实权限对一遍：随便挑一个 FAIL 项，手动验证它真的被堵住了。

## 自测

```bash
python scripts/env_isolation_check.py --self-test    # 17 个用例
```

反例里有一组是「看起来能过、其实已经被绕过」的形态：`"true"` 字符串冒充 `kill_switch`
（脚本按类型判，不按真值判）、漏填 `shared_machine` 被当成不共享（现在判 `E_MISSING`）、
`sandbox=none` 却开着 `merge=auto`（自动合并必须在容器或虚拟机里）。
