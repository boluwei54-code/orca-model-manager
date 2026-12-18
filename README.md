# Orca Model Manager

**1.0.2 Beta · by m1cr0wave · [MIT](LICENSE)**

![Model Manager with sample data](assets/cover.png)

**1.0.2 测试版** · [固定下载页](https://github.com/boluwei54-code/orca-model-manager/releases/tag/v1.0.2)

升级提示：旧版加密密钥不会自动迁移。重新填写后，Key 与 URL 将以明文保存在本机。点击「测试连接」会向默认模型发送“你好”，只有收到完整的非空文本才算成功，可能产生 API 费用。

## English

Previously encrypted keys are not automatically migrated. Re-entering a key saves it in plain text. The connection test sends “你好” to the default model and requires a completed text reply. API charges may apply.

Select models from multiple providers in the same Codex or Claude Code menu on macOS. Switching providers can send earlier messages and tool results to the newly selected provider. The panel is in Chinese. Official models remain available through each client’s own login.

1. Install Orca 1.4.248 or later, Python 3 and at least one of the clients. Install the plugin from the directory or extract the release ZIP and run `orca plugin install "$PWD"` in the extracted folder.
2. Review the permissions. This trusted worker runs with your user privileges, configures Orca launch commands and stores API keys and URLs in plain text in ~/.orca/model-manager/providers.json.
3. Open **模型路由**, enter a trusted HTTPS base URL and key, then click **保存并接入**. The plugin checks the models endpoint. If unavailable, enter a model ID manually. The status bar item keeps the worker running while enabled. Start a new chat and choose the model marked Claude or Codex for that client.

The gateway must support OpenAI Responses. Some Claude requests also need Messages. A third-party provider may receive chat history, project context and tool data. API charges may apply. Each client has its own provider settings.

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
- 聊天菜单会同时显示多家供应商的模型。在顶部选择客户端后，可分别管理地址、密钥和模型。修改配置后请新建聊天刷新列表。

### Codex 与 Claude Code 模型适配

当 Codex 使用已配置的 `openai_https` 时，插件为本次启动创建本地 Responses 转发入口。官方请求通过 HTTPS 发给 ChatGPT，第三方请求使用所选供应商的密钥。其他配置沿用双后台兼容模式。旧会话的后台进程需要重新启动才能加载新版。

Codex 启动时会为当前进程建立临时模型目录，补充第三方别名的工具、图片和推理档位信息。下表三个系列使用 131072 token 的本地上下文预算，按 95% 计算可用空间。该预算用于客户端估算，网关实际限额可能不同。旧版 Codex 无法载入目录时会退回菜单追加模式，可能出现元数据警告。

Claude Code 的常规消息和工具请求会先转换为 Responses 格式，再应用下表的适配。只有收到完整的成功结束事件并校验工具参数后，插件才将工具调用交给 Claude Code。无法转换的原生特性仍要求网关支持 Messages 接口。

| 模型系列 | 适配行为 |
| --- | --- |
| DeepSeek V4.1 Flash | 过滤空文本。工具与 JSON Schema 同时出现时，用提示约束最终答案，保留实际工具调用。 |
| Kimi K3.1 Pro | 在 Codex 同线程路由中，将创建、读取和更新目标的工具转换为 Kimi 可调用的函数，并在返回时还原。指定函数时只发送目标函数并要求调用。顶层对象的 JSON Schema 转为 JSON 对象模式并附上结构要求。 |
| GLM 5.3 | 推理档位为 low、high、max。串行使用工具。当前请求含图片时提示切换模型，历史图片以文字标记。 |

以上行为针对已测试的网关。提示约束不能保证严格遵守 JSON Schema，调用方应核验结果。第三方请求会带上会话历史和工具结果，合并完全相同的模型切换说明，并过滤加密推理。工具执行结果可能包含敏感数据，请只使用可信的 HTTPS 服务。网关对图片和压缩接口的支持可能不同。

## 数据和停用

选择第三方模型会向网关发送请求，可能包含历史文字、工具和项目上下文。跨模型切换不保证附件和工具状态完整继承。请勿把密钥或未脱敏截图发到 Issue。

网关地址和密钥以明文保存在 `~/.orca/model-manager/providers.json`，卸载后保留。请勿共享该文件。修改地址须重新填写密钥。若显示「尚未配置密钥」，在当前供应商卡片填写 API Key，点击「保存 Key」。已有密钥时可直接输入新值并点击「更新 Key」。面板不会回显已保存的密钥。

路由实现随插件安装。运行时在 `~/.orca/model-manager` 保存供应商元数据、两个启动入口、独立 Codex 数据和会话状态。禁用或卸载时插件尝试撤销自己的入口，后台不可用时启动入口回退到官方客户端。已经运行的会话需要关闭后重新新建。卸载不会主动删除本地会话目录。若异常退出后仍有残留入口，可在 Orca 设置里移除指向该目录的两个启动命令。
