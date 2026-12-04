# Install

Source: https://github.com/aicodeking/deepseek-stack MIT.

Vault layout is flat. This parent installs as `deepseek-stack`. Each child skill installs as its own leaf name, beside this parent. Do not install the parent and leave the children only inside it. An agent that only has the parent cannot open a child by a relative path after a flat install.

Check:

```bash
python scripts/check_pack.py
```

Exit 0 is `OK children=29`. Exit 1 lists the mismatch.
