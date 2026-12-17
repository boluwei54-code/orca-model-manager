# 模型路由 · Model Manager

适用于 macOS 上的 Orca 1.4.246 及以上。面板对应 Codex 和 Claude Code 两个原生聊天入口。它使用本机可信 worker 调用 Python，能以当前用户权限读写适配器配置。仅安装自己信任的版本。

## 下载和安装

[下载最新版 ZIP](https://github.com/boluwei54-code/orca-model-manager/releases/latest/download/orca-model-manager-macos.zip) · [版本记录与 SHA-256](https://github.com/boluwei54-code/orca-model-manager/releases)

这是社区插件，仅支持 macOS。请先安装 Orca、Codex CLI、Claude Code 和 Apple 命令行工具。解压到固定目录后，在终端进入包含 orca-plugin.json 的文件夹。可先运行以下命令检查环境。

```sh
/usr/bin/python3 -B adapter/scripts/migrate.py check
```

首次安装需要自己的 DeepSeek 兼容网关和 API Key。内置型号为示例，请按实际网关调整。不要在 GitHub Issue 中粘贴密钥、未脱敏的截图或会话。

启动 Orca，在终端进入本目录运行 `orca plugin install "$PWD"`。核对来源和权限后使用 Orca 输出的批准命令。打开 `orca plugin open local.model-manager`。若终端找不到 orca，使用 /Applications/Orca.app/Contents/Resources/bin/orca。

已有 v2.1 适配器时直接读取 ~/.orca/models/config.json。新 Mac 需要 Claude Code、Codex、Apple 命令行工具和 Python 3.9+。用面板打开安装终端，或在本目录运行 `/bin/zsh adapter/Install.command`。安装程序将创建 ~/.orca/deepseek 和 ~/.orca/models，遇到同名目录或自定义启动器会停止。官方模型需在各自客户端完成登录。

## 使用

在 API 供应商中点新增，填写名称、基础 URL、API Key 和默认模型 ID。保存后可测试连接，启用后新建聊天。测试会使用 Bearer 密钥访问基础 URL 下的 /models。根地址自动添加 /v1，自定义路径按原样使用。添加其他模型时可从测试结果选择，也可以手填。勾选使用该模型的客户端并保存。列表接口可用不保证所有型号都支持 Responses API 或工具调用。默认型号需同时在两边可用。两个入口开关即时切换 Orca 的启动命令，模型分配点保存后生效。请新开会话，模型列表可能有缓存。旧后台继续用之前的配置。

保留初始 DeepSeek 网关，可增加 32 个供应商，点击顶部 Codex 或 Claude Code，再点供应商的选用即可独立切换。两端共享供应商资料、密钥和该供应商的默认型号。管理模型中可单独设置其他型号的可见性。初次安装仍需先配置 DeepSeek 网关。第三方需要 OpenAI Responses，Claude 的部分请求还需要兼容 Anthropic Messages。仅支持 Chat Completions 的网关无法使用。新增配置存放于 ~/.orca/models/providers.json。更改 URL 需重新输入 Key。轮换密钥或删除供应商会使旧会话失去旧密钥。密钥存入 macOS 钥匙串，面板不显示密钥。HTTP 只适合可信网络。切换模型可能将历史文字发给第三方。工具结果、附件和上下文压缩不保证跨供应商继承。没有改动官方登录文件。

初始网关模型保存前备份到 ~/.orca/models/config.before-panel.json。卸载插件前需要停用路由时，请先关闭两个入口。单独卸载面板会保留路由、会话和钥匙串。独立 Claude Agent Teams 入口不受这两个开关控制。
