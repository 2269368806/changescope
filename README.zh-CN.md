# ChangeScope

**说好只修导航栏，为什么计税逻辑也变了？**

[交互演示](https://2269368806.github.io/changescope/) · [English](README.md) · [下载](https://github.com/2269368806/changescope/releases) · [配置说明](docs/policy.md)

[![ChangeScope interactive example](assets/example.png)](https://2269368806.github.io/changescope/)

在 AI 完成任务后，列出允许修改的目录。工具会检查工作区、暂存区和 Git 没有忽略的新文件。重命名前后的路径都会检查。只需要 Python 3.10 以上版本和 Git，无需 API 密钥。

```sh
pipx install 'git+https://github.com/2269368806/changescope.git@v0.1.0'
changescope demo
changescope check --only 'src/nav/**' --only 'tests/**'
```

没有 pipx 也可以从发布页下载 `changescope.pyz`，运行 `python changescope.pyz demo`。演示故意包含一个越界文件，不会读取你的仓库。

- 提交前运行 `changescope check --staged`，只检查暂存区。
- 提 PR 前运行 `changescope check --base origin/main`，只看分支上已提交的改动。
- 运行 `changescope init` 生成 `.changescope.json`。默认模板要求改动 src 时补充测试，也会提醒新增的待办注释。已有配置会保留。
- 接入 GitHub 时，先在目标分支提交配置，再把[示例](examples/pull-request.yml)复制到 `.github/workflows/scope.yml`。Action 读取目标分支上的规则。
- `--format json` 便于接入编辑器。退出码 0 表示通过，1 表示违反规则，2 表示命令或配置有误。`--strict` 会把警告视为错误。

工作区检查会包含任务开始前就存在的修改。要隔离一次 AI 任务，请先准备干净的 Git 工作树。工具只看最终差异，无法判定作者、阻止写入或确认测试有效。报告会包含文件名，不包含新增代码原文。二进制文件只提醒人工检查。

如需逐行批注，可使用 [Hunkpaper](https://2269368806.github.io/hunkpaper/)。便携版 .pyz 请放在仓库外，以免下载文件本身被识别为新增改动。
