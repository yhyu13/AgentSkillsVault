# 最小代码样本

这个样本只用 Python 代码验证 AST 建图，不含文档或媒体，因此不会触发媒体语义后端。在隔离环境安装官方 `graphifyy`，从技能根目录执行：

```powershell
python scripts/build_graph.py --root examples/mini-repo --code-only
python scripts/self_test.py
```

打包入口会完成目录审计、官方 CLI 构建、三件套结构验收与来源文件校验，并写 `graphify-out/AUDIT_RECEIPT.json`。`main.py` 调用 `load_config` 和 `build_report`，`report.py` 根据配置生成标题；建图后回读 `report.py` 的函数来源。

仓库内的 `graphify-out` 是人工保存的验收快照：`graph.json` 与报告来自本次官方 CLI 实测，`graph.html` 的社区标签插入已做转义修正。交互页仍可能从 CDN 加载 vis-network，所以快照可审阅，但不能当作完全离线页面的证明。

`main()` 可能与 `main.py` 文件节点产生名称歧义，因此 `path` 示例应使用完整节点 ID。