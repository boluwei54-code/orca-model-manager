# Orca Model Manager

**1.0.0 Beta · by m1cr0wave · [MIT](LICENSE)**

![Model Manager with sample data](assets/cover.png)

**1.0.0 测试版** · [固定下载页](https://github.com/boluwei54-code/orca-model-manager/releases/tag/v1.0.0)

升级提示：旧版加密密钥不会自动迁移。重新填写后，Key 与 URL 将以明文保存在本机。点击「测试连接」会向默认模型发送“你好”，只有收到完整的非空文本才算成功，可能产生 API 费用。

## English

Previously encrypted keys are not automatically migrated. Re-entering a key saves it in plain text. The connection test sends “你好” to the default model and requires a completed text reply. API charges may apply.

Select models from multiple providers in the same Codex or Claude Code menu on macOS. Switching providers can send earlier messages and tool results to the newly selected provider. The panel is in Chinese. Official models remain available through each client’s own login.

1. Install Orca 1.4.248 or later, Python 3 and at least one of the clients. Install the plugin from the directory or extract the release ZIP and run `orca plugin install "$PWD"` in the extracted folder.
2. Review the permissions. This trusted worker runs with your user privileges, configures Orca launch commands and stores API keys and URLs in plain text in ~/.orca/model-manager/providers.json.
3. Open **模型路由**, enter a trusted HTTPS base URL and key, then click **保存并接入**. The plugin checks the models endpoint. If unavailable, enter a model ID manually. The status bar item keeps the worker running while enabled. Start a new chat and choose the model marked Claude or Codex for that client.

The gateway must support OpenAI Responses. Some Claude requests also need Messages. A third-party provider may receive chat history, project context and tool data. API charges may apply. Changing a provider key affects both clients using it.

Disable old 2.x launch overrides before upgrading. Disabling the plugin restores native launch commands for new sessions. Local session data remains under `~/.orca/model-manager`. Reinstallation may require entering the key again.

![Providers, models and connection settings with fictional data](assets/providers.png)

## 中文

macOS 上的 Orca 社区插件。Codex 和 Claude Code 各自选择 API 供应商，仍可在原生聊天中选择官方模型。官方账号登录由各自客户端管理。

[下载 macOS 插件](https://github.com/boluwei54-code/orca-model-manager/releases/latest/download/orca-model-manager-macos.zip) · [发布记录和 SHA-256 校验文件](https://github.com/boluwei54-code/orca-model-manager/releases)

## 安装

需要支持可信插件的 Orca、可运行的 `/usr/bin/python3`，以及 Codex 或 Claude Code。建议使用最新版 Orca。缺少 Python 时可安装 Apple 命令行工具。插件使用 Orca 内部启动设置，版本变化可能影响兼容性。

1. 解压后用 Orca 安装包含 `orca-plugin.json` 的文件夹。也可以在该目录运行 `orca plugin install "$PWD"`，审核权限后按提示批准。插件以当前用户权限执行本机代码，明文保存密钥。
2. 在侧栏打开「模型路由」，输入 API Base URL 和 API Key，点「保存并接入」。无需单独安装适配器或使用 CC Switch。
3. 新建原生聊天，在模型菜单中选择供应商的型号。旧后台可能保留旧目录。Orca 1.4.248 及以上版本会自动启动已启用的插件后台。状态栏显示 Model Manager。请选择与当前客户端同名的模型条目。

从 2.x 升级时，请先在旧版关闭两个入口。若已经卸载，在 Orca 设置里检查 Claude 和 Codex 的启动命令，移除指向旧版 `~/.orca/deepseek` 或 `~/.orca/models/codex` 的自定义命令。插件不会覆盖其他启动器，也不会自动读取旧钥匙串。

## 网关与模型

- 推荐可信 HTTPS 地址，例如 `https://api.example.com/v1`。根地址自动补 `/v1`，自定义路径原样使用。HTTP 会明文传输密钥和对话。
- 自动模式用 Bearer 密钥访问 `/models`，优先选择 DeepSeek Flash，其次选择其他可能的文本型号。若不支持列表查询，可手填模型 ID 跳过查询。手填不会验证密钥。接口能列出模型不保证实际推理可用。
- Codex 需要 OpenAI Responses API。Claude Code 的常规流式文本通过 Responses 转换，部分请求还需兼容 Messages。仅支持 Chat Completions 的网关暂不适用。
- 聊天菜单会同时显示多家供应商的模型。顶部选择客户端后可设置首选供应商。两端共享同一家供应商的地址、密钥和默认型号。可在「管理模型」单独调整其他型号的可见性。同一聊天可直接切换模型，历史消息和工具结果可能发送给新供应商。修改配置后请新建聊天刷新列表。

## 数据和停用

选择第三方模型会向网关发送请求，可能包含历史文字、工具和项目上下文。跨模型切换不保证附件和工具状态完整继承。请勿把密钥或未脱敏截图发到 Issue。

网关地址和密钥以明文保存在 `~/.orca/model-manager/providers.json`，卸载后保留。请勿共享该文件。修改地址须重新填写密钥。若显示「尚未配置密钥」，在当前供应商卡片填写 API Key，点击「保存 Key」。已有密钥时可直接输入新值并点击「更新 Key」。面板不会回显已保存的密钥。

路由实现随插件安装。运行时在 `~/.orca/model-manager` 保存供应商元数据、两个启动入口、独立 Codex 数据和会话状态。禁用或卸载时插件尝试撤销自己的入口，后台不可用时启动入口回退到官方客户端。已经运行的会话需要关闭后重新新建。卸载不会主动删除本地会话目录。若异常退出后仍有残留入口，可在 Orca 设置里移除指向该目录的两个启动命令。
