# Media Factory Windows 绿色版

## 运行与持久化

完整交付目录包含 `MediaFactory.exe`、Electron 资源、两个独立内嵌 Python、原版 Open WebUI、已安装的业务包和 FFmpeg。无需安装 Python、Node.js 或 Docker，不创建服务，不修改系统环境变量，不需要管理员权限。不要只复制 EXE，必须保留同目录资源。

双击 `MediaFactory.exe` 会先显示启动提示，随后打开原版 Open WebUI。界面默认启用上游轻量模式，跳过本地向量库及部分本地音频组件；需要界面自带本地文档检索或语音组件时，可设置 `USE_SLIM_DOCKER=false`。项目故障知识与视频生产由独立 Agent 和 MCP 提供。项目内启动自动读取现有 `.env`，不弹配置窗口；模型列表显示 `AGENT_MODEL` 配置的实际模型，业务路由将请求交给动漫、财经、语言学习或发布 Agent。关闭主聊天窗口会退出客户端并回收它启动的服务、MCP、浏览器发布进程和 FFmpeg；不会终止其他软件启动的 Python 进程。

默认数据目录为 `%APPDATA%\MediaFactory`，与程序目录分离。可通过启动进程的 `MEDIA_FACTORY_HOME` 指定另一个可写目录。升级时替换程序目录，保留数据目录。同一构建版本仅在首次启动时同步发布器运行资源；Agent 模型与故障检索模块在实际请求时加载，MCP 在 GUI 启动等待页期间连接，工具就绪后进入聊天界面，随后保持会话供后续任务使用。

数据目录内容：

- `config.env`：模型及业务凭据，只保存在本机，不回显配置值。
- `agent.sqlite`：Agent 检查点、调用回执、暂停请求和故障知识。
- `open-webui`：原版聊天界面的数据库及上传文件。
- `workspace/data`、`workspace/cache`：现有业务模块使用的数据、后台任务文件及成片。
- `logs`：入盘前原始的本地服务日志。
- `browser`：桌面窗口的浏览器配置。

已有业务数据和账号凭据需要按原项目路径迁入 `workspace/data`，或者配置项目现有的远端 D1、R2 和账号路由。不会自动复制开发机 `.env`、Cookie、OAuth Token、生产数据库或历史视频到成品。

从当前项目启动时自动复用现有配置，首次复制到用户数据目录，之后保留本地配置。以下仅供迁移到未配置的新电脑时参考，不是日常操作步骤：

```dotenv
DASHSCOPE_BUSINESS_LINE=finance
DASHSCOPE_API_KEY_FINANCE=你的密钥
# 也可改为独立 Agent 模型配置，以下三个必须一起设置。
# AGENT_API_KEY=你的密钥
# AGENT_BASE_URL=https://你的模型服务/v1
# AGENT_MODEL=支持工具调用的模型
AGENT_EMBEDDING_MODEL=text-embedding-v3
AGENT_EMBEDDING_DIMENSIONS=1024
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=你的LangSmith密钥
LANGSMITH_PROJECT=media-factory
LANGSMITH_ENDPOINT=https://apac.api.smith.langchain.com
```

故障知识需要支持 Embedding 的接口，可通过 `AGENT_EMBEDDING_API_KEY` 和 `AGENT_EMBEDDING_BASE_URL` 单独配置。导入和检索故障资料时会调用 Embedding 接口。

视频生产、云端工作流和平台发布仍需要原业务凭据及授权。浏览器发布适配器沿用项目已有 media-publisher 源码与运行资源，构建机会一并复制；OAuth、扫码登录和平台账号授权不会预置。工具审批当前关闭，发布按用户任务执行。

## 聊天、审批和恢复

Open WebUI 将聊天 ID 转发到本地 OpenAI 兼容网关。每个用户的聊天映射到固定 LangGraph 任务。路由沿用上一轮业务处理追问，恢复时直接使用检查点中的业务。升级到专用 Agent 后请新建聊天。流式回复包含真实文本增量和工具执行状态。

当前不启用工具审批，采集、生产和发布不再要求逐步确认。以后可在 `agent/approval_policy.py` 配置工具名单，通过 Deep Agents 的 `interrupt_on` 原生审批。缺少业务信息时仍在当前聊天询问。

`/恢复` 从最近检查点继续；暂停时直接回复“继续”。结果不确定的操作停止自动重试，避免重复发布，需要先核对实际业务结果。

等待审批时本地 MCP 会话保持长驻。关闭整个客户端或进程崩溃仍可能中断原业务的本地后台线程，重启后先检查实际产物和远端状态。图检查点不等于媒体计算进程快照。

工具返回本地视频后，聊天提供签名预览链接。仅允许预览本工作区 `cache` 内的视频文件，支持 HTTP Range，不暴露任意本地文件。

## 故障诊断、记忆和评估

管理窗口可导入项目文档、录入历史错误、执行语义检索并保存已核验的解决方案。故障资料及向量索引保存在 `agent.knowledge.sqlite`，旧版故障资料如有需要可重新导入。Agent 根据故障按需检索并引用来源。

同一聊天的短期记忆由 LangGraph 检查点维护。跨聊天偏好使用 Deep Agents 原生长期记忆（底层使用 LangGraph Store），按用户保存在 `agent.sqlite`。

执行链路、模型用量、耗时、异常、人工反馈、数据集与实验由 LangSmith 管理。管理页提供启用状态和入口；同一聊天按 `thread_id` 关联。未启用时不写本地 Trace；旧本地执行记录保留，未自动上传。模型费用依赖 LangSmith 对应模型价格配置。

人工验收和诊断正确性在 LangSmith 标注。RAG 实验通过原生 `Client.aevaluate` 执行，项目提供来源召回率、来源相关性和关键词命中的领域评分；关键词命中不等同于答案正确，不自动转换为验收标签。

源码运行示例：

```powershell
python ops/desktop/diagnostics_cli.py index --database cache/rag-eval.sqlite --documents cache/diagnostics/documents
python ops/desktop/diagnostics_cli.py upload-cases --dataset media-factory-diagnostics --cases cache/diagnostics/cases.json
python ops/desktop/diagnostics_cli.py rag-eval --database cache/rag-eval.sqlite --dataset media-factory-diagnostics
```

首次上传使用新的数据集名称，后续通过 LangSmith 管理样本和版本。评估使用独立文档索引，不混入待评估错误查询；命令返回原生实验链接。桌面管理页也可上传样本并启动实验。项目不携带历史知识、运行日志或验收标签。

## 从源码构建

构建机需要 Windows x64、Python 3.12，以及可访问官方 Python、Electron 和 PyPI 下载服务的网络。先在 `integrations/media-publisher` 准备 `npm ci` 和 `npm run build:dir`，并准备 PATH 中的 `ffmpeg.exe` 与同目录 `ffprobe.exe`。这些要求只适用于构建机。界面运行时位于 `resources/app/python`，Agent 运行时位于 `resources/app/agent-python`，各自安装依赖与业务包，避免上游 LangChain 版本约束冲突。

```powershell
uv run --locked --no-editable --no-dev python ops/desktop/build_portable.py
```

依赖统一读取根目录 `pyproject.toml` 和 `uv.lock`，界面与 Agent 分别按锁文件导出并校验哈希安装。临时 requirements 保存在 `cache/desktop-build/`，不单独维护依赖清单。Python 业务代码全部安装进各自的 `site-packages`，发布器运行资源位于 `resources/app/services`，用户工作区只保存可写数据和外部发布器资源。

输出目录为 `dist/MediaFactory`，不生成 Setup 安装包。构建脚本会校验 Electron SHA256、打包内嵌 Python、安装实际依赖并验证 Open WebUI 和网关导入。`--prepare-only` 仅准备资源，不是完整构建，也不能视为可用交付。

原版 Open WebUI 使用其发行包自带前端，未修改核心 UI；保留原品牌与许可证。Electron、Open WebUI、FFmpeg、Python 和 media-publisher 的许可证随各自资源保留，分发时需遵守其许可要求。

实现依据：[Open WebUI 配置](https://docs.openwebui.com/reference/env-configuration/)、[Electron 手动分发](https://github.com/electron/electron/blob/main/docs/tutorial/application-distribution.md)、[Python 内嵌发行版](https://www.python.org/downloads/release/python-31210/)。

桌面 Agent 默认复用项目已有百炼密钥，使用 `qwen3.7-plus`，通过独立 `AGENT_*` 配置绑定真实模型，不改变各业务工具的生产模型配置。业务 MCP 不作为模型显示；Agent 可调用全部现有 MCP 工具，工具审批当前关闭。

新聊天首页的大标题显示“Media Factory”；模型选择器保留真实模型名，例如 `qwen3.7-plus`。该显示由桌面容器的 `branding.js` 定制，不修改原版 Open WebUI 的核心前端文件或模型标识。

Agent 使用 Deep Agents `create_deep_agent` 模型与工具循环，MCP 工具直接注册到 `tools`；查询工具内部每 15 秒检查进度，等待期间不调用模型。消息和工具进度使用框架原生 `astream`，只读重试使用 `ToolRetryMiddleware`。标题、标签、推荐追问、自动补全及查询改写的自动模型请求均关闭。


### 启动工具准备

打开 GUI 后，聊天服务启动与全部 MCP 会话初始化并行进行。启动等待页保持显示，
聊天服务和 MCP 工具全部就绪后进入聊天界面。会话复用到应用退出，首次聊天不再触发初始化。
准备过程只连接服务和读取工具定义，不调用模型或执行业务。MCP 初始化失败时健康检查返回不可用，
启动超时由现有桌面错误提示报告，详情写入原始日志。


项目目录内启动桌面版时，`MEDIA_PUBLISHER_DIR` 指向项目的 `integrations/media-publisher`，与项目命令行共用该目录下的发布服务和账号会话，不复制或清除已有 Cookie。移出项目的独立绿色版继续使用其外部工作区。


同一用户和聊天始终使用同一个任务检查点，任务标识不包含模型名称，切换模型后继续原上下文。此次调整不迁移旧版按模型划分的检查点。

Agent 的 MCP 接入使用官方 `langchain-mcp-adapters`：`MultiServerMCPClient.session` 保持 stdio 长连接，`load_mcp_tools` 负责工具发现、Schema 及多模态结果转换。业务拦截器仅处理后台轮询等待、发布预览摘要和图片附件；结构化回执从 Adapter 的工具产物读取。独立命令行脚本继续使用 `media_factory_mcp.client.ProjectMCP`。
