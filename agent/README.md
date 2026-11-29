# 独立 AI Agent

本模块使用 `langchain.agents.create_agent` 管理模型决策、工具执行和后续推理，通过 `langchain_openai.ChatOpenAI` 接入模型并调用项目 MCP。业务数据经 MCP 读写 D1；本地 SQLite 保存 LangGraph 检查点、长期记忆、工具回执及故障资料；追踪、人工反馈、数据集与实验由 LangSmith 管理。

## 安装与配置

在项目根目录执行（Python 3.12）：

```powershell
uv sync --locked --no-editable --no-dev --extra agent
```

默认复用 `.env` 中现有的百炼配置，包括 `DASHSCOPE_API_KEY`、`DASHSCOPE_BASE_URL`、`DASHSCOPE_MODEL` 和业务线密钥选择规则。模型必须支持 OpenAI 兼容的 `tools` 和 `tool_calls`。

只配置了业务线密钥时，还需设置 `DASHSCOPE_BUSINESS_LINE=finance` 或 `DASHSCOPE_BUSINESS_LINE=language_learning`，选择项目对应的密钥。LLM 所用密钥与本次连接哪些 MCP 服务分别配置。

也可以在 `.env` 或环境变量单独配置以下三个参数：

```dotenv
AGENT_API_KEY=你的密钥
AGENT_BASE_URL=https://你的模型服务/v1
AGENT_MODEL=支持工具调用的模型名称
```

工具继续读取项目现有的 D1、素材、发布账号等配置。不要将密钥放入任务描述。检查点包含任务、工具参数及结果，应保护 `data/agent` 目录。

## 运行

```powershell
$env:DASHSCOPE_BUSINESS_LINE = "finance"
uv run --locked --no-editable --no-dev --extra agent python -m agent run finance-check-001 "读取财经生产配置，查询稿件余量并汇总" --business finance
uv run --locked --no-editable --no-dev --extra agent python -m agent status finance-check-001
uv run --locked --no-editable --no-dev --extra agent python -m agent resume finance-check-001
```

`--business` 可选 `anime`、`finance`、`language_learning` 和 `publishing`。省略时由无工具的模型路由识别业务。专用 Agent 只加载对应技能和工具。发布 Agent 使用统一发布 MCP，并加载动漫 YouTube 发布需要的动漫工具。`agent_request_input` 用于询问日期等缺失信息。

执行控制参数：`--max-steps 60`（每次执行的模型调用次数上限，由框架的 `ModelCallLimitMiddleware` 管理）、`--max-attempts 3`（只读工具最大尝试次数）、`--tool-timeout 180`、`--llm-timeout 180`、`--run-timeout 1800`（每次执行的时间预算，不含 MCP 连接与发现，单位秒）。MCP 初始化和发现使用 `--llm-timeout` 作为请求超时。达到模型调用次数上限、超时或进程中断后，可恢复相同任务；恢复时开始新的执行预算。已完成的命令行任务不能重用 ID。

业务 Agent 使用独立版本的检查点。升级后请新建聊天或命令行任务，业务产物与发布回执保留。

## 暂停与人工审批

```powershell
uv run --locked --no-editable --no-dev --extra agent python -m agent pause finance-check-001
uv run --locked --no-editable --no-dev --extra agent python -m agent resume finance-check-001 --response '{}'
```

暂停请求在当前操作结束后的图节点边界生效，不会强行终止当前工具调用。独立部署的远程工作流继续运行；原有 stdio MCP 的本地线程任务仍受 MCP 子进程生命周期约束，退出或进程崩溃可能中断这些后台任务，恢复后应先查询任务文件与实际产物，再决定是否重新启动，不能把图检查点视作媒体计算进程的检查点。

当前工具审批关闭，采集、生产、写库及发布按用户任务直接执行，不需要再次回复同意。审批策略入口为 `agent/approval_policy.py`：在 `APPROVAL_REQUIRED_TOOLS` 添加工具名即可通过 `HumanInTheLoopMiddleware(interrupt_on=...)` 启用原生审批。只读分类仍用于重试和回执去重。

缺少日期等业务信息仍通过聊天询问。操作结果不确定时，Agent 使用查询工具核对回执；不能确认时报告状态，不重复执行，也不要求人工授权重试。

实现入口为 `agent/agent.py`，职责分工如下：

- `agent/agent.py`：组合模型、工具、系统提示词和检查点，`create_media_agent` 返回 LangChain 实例。
- `agent/llm.py`：创建 `ChatOpenAI`；用量统计使用官方 `UsageMetadataCallbackHandler`。
- `agent/mcp_client.py`：通过官方 MCP Adapter 复用会话、发现工具并处理业务拦截。
- `agent/middleware.py`：处理业务参数校验、暂停、预算和调用回执；MCP 客户端保存在 `mcp_tools`，框架保留的 `tools` 属性仅用于注册工具列表。
- `agent/streaming.py`：消费框架 `astream` 的消息、工具更新和业务进度，转换为聊天事件。
- `agent/diagnostics/tracing.py`：配置 LangSmith 客户端及追踪项目。
- `agent/diagnostics/evaluation.py`：导入 LangSmith 数据集，用原生评估器运行诊断实验。
- `agent/__main__.py`、`apps/desktop/runtime.py`：运行 Agent，读取结果并交给终端或聊天界面。

核心结构如下：

```python
model = create_chat_model(settings, usage)
agent = create_agent(
    model=model,
    tools=[*registered_tools, agent_request_input],
    system_prompt=system_prompt,
    checkpointer=saver,
)
result = await agent.ainvoke(state, config)
```

LangChain 负责完整的模型与工具循环；上下文摘要使用 `SummarizationMiddleware`。项目中间件处理业务参数校验、暂停和调用回执，不再自行搭建决策与执行节点。检查点使用框架支持的 `AsyncSqliteSaver`，补充业务信息通过 `interrupt/Command` 恢复。同一任务由文件锁禁止并行运行。

工具完成后先保存调用回执，再推进图状态。只读查询按调用 ID 缓存，允许多次轮询；有副作用的工具按工具名与规范化参数去重，避免模型换用调用 ID 重复执行。后台任务返回的 `task_path` 会随工具结果持久化。

外部 API 与本地检查点无法组成事务，因此不承诺跨系统严格一次执行。若副作用执行中超时、报错或崩溃，回执保持不确定状态；恢复后交回 Agent 查询业务记录，不直接重复执行。

操作结果不确定时先查询业务回执，不自动重复副作用。只读请求通过 `ToolRetryMiddleware` 有限重试后将错误交回 LLM；模型请求关闭 SDK 自动重试，失败后保留检查点，由用户恢复任务；读取超时、流中断和输出截断不自动重发。副作用不会自动重试。审批拒绝和工具结果都进入会话，供模型调整下一步。

## Docker

在现有镜像中启用可选依赖，不改变原镜像默认行为：

```powershell
docker build --build-arg INSTALL_AGENT=true -t media-factory-agent .
docker run --rm --env-file .env -v "${PWD}/data:/app/data" -v "${PWD}/cache:/app/cache" media-factory-agent python -m agent run check-001 "查询财经稿件余量" --business finance
```

后续状态、审批和恢复使用同样的镜像及目录挂载。媒体文件路径必须在容器内有效，生产和发布仍需部署相应系统依赖及凭据。命令行和桌面端共用同一 Agent 构造入口，当前实现面向单机任务。

实现依据：[LangGraph 持久化](https://docs.langchain.com/oss/python/langgraph/persistence)与[人工中断](https://docs.langchain.com/oss/python/langgraph/interrupts)。

## Token 消耗控制

Agent 根据启动工具返回的 `poll_tool` 和 `task_path` 调用查询工具。查询工具内部每 15 秒检查一次，直到完成或失败；等待期间不额外请求模型。上下文压缩由 LangChain 摘要中间件管理。


## 记忆与故障检索

短期记忆由 LangChain 线程状态、`SummarizationMiddleware` 和 LangGraph `AsyncSqliteSaver` 检查点管理。长期记忆使用 LangGraph Store，按用户隔离；每轮注入已保存规则，`agent_save_memory` 保存完整规则。沿用原有用户命名空间和 `/AGENTS.md` 存储格式，新聊天可读取已有长期偏好。

故障资料通过 LangChain 的 `RecursiveCharacterTextSplitter` 分块，由 LangGraph 的 `AsyncSqliteStore.asearch` 做向量检索。Agent 需要资料时调用 `agent_search_diagnostics`。可设置 `AGENT_EMBEDDING_API_KEY`、`AGENT_EMBEDDING_BASE_URL`、`AGENT_EMBEDDING_MODEL` 和 `AGENT_EMBEDDING_DIMENSIONS`。向量维数默认 1024，须与模型输出匹配。更换向量维数时使用新知识库文件并重新导入文档。

## LangSmith

在项目 `.env` 中配置：

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=你的LangSmith密钥
LANGSMITH_PROJECT=media-factory
LANGSMITH_ENDPOINT=https://apac.api.smith.langchain.com
```

LangSmith API Key 与模型服务密钥独立，在 LangSmith 设置页创建。上述接口对应亚太组织，页面为 `https://apac.smith.langchain.com`；区域按组织所在的数据区选择，与使用者的物理位置无关。其他区域或企业部署使用对应 `LANGSMITH_ENDPOINT`，管理页入口随接口配置切换。未启用追踪时 Agent 可以运行；启用追踪而没有密钥时会明确报错。桌面管理页显示启用状态，并提供 LangSmith 入口。

任务、模型调用、工具调用和检索链路由 SDK 原生记录；`thread_id` 关联同一聊天，运行结果中的 `run_id` 对应本次原生执行。模型与工具耗时、Token 用量和异常在 LangSmith 查看；模型费用取决于 LangSmith 是否已配置对应模型价格。执行记录和评分不再双写本地 Trace 表；旧本地记录保留，未自动上传。

人工验收、反馈、标注队列、实验比较与指标聚合使用 LangSmith 页面。框架运行完成不能直接等同于业务验收成功；使用实际产物和业务回执进行人工评分。

## 故障诊断数据集与实验

先准备独立文档索引，再将有来源的 JSON 标注集上传为新的 LangSmith 数据集：

```powershell
python ops/desktop/diagnostics_cli.py index --database cache/rag-eval.sqlite --documents cache/diagnostics/documents
python ops/desktop/diagnostics_cli.py upload-cases --dataset media-factory-diagnostics --cases cache/diagnostics/cases.json
python ops/desktop/diagnostics_cli.py rag-eval --database cache/rag-eval.sqlite --dataset media-factory-diagnostics
```

首次上传创建新数据集；后续样本编辑和版本管理在 LangSmith 完成。样本保留 `id`、`query`、`provenance`、`relevant_sources`、`expected_term_groups`、`annotation_source`，不能把评估查询导入文档索引。

`Client.aevaluate` 负责运行样本、保存实验和关联评估反馈。项目只提供来源召回率、来源相关性和诊断关键词命中三个领域评分函数，不再自行管理评估表或汇总报告。关键词命中不代表诊断正确；实际答案的正确性在 LangSmith 进行人工标注。命令返回原生实验链接，不会自动运行生产或发布。

参考：[框架中间件](https://docs.langchain.com/oss/python/langchain/middleware/built-in)、[LangSmith SDK](https://reference.langchain.com/python/langsmith)与[原生评估](https://reference.langchain.com/python/langsmith/evaluation)。


### MCP 与模型职责

业务工具全量注册，由宿主 Agent 判断何时调用。MCP 内部不请求文本生成和视觉理解模型。
财经字幕翻译、重点句排版和章节标题由宿主通过 `finance_get_video_editorial_input` 取得输入后定稿；
动漫封面取证返回图片，由宿主识别，桌面 Agent 将图片作为多模态工具结果交给当前模型。
因此封面识别要求宿主模型支持图片输入，工具执行要求宿主模型支持工具调用。
生图、TTS、ASR 专用服务独立保留。


### 当前时间上下文

每次模型调用通过中间件动态读取 `datetime.now().astimezone()`，追加到系统消息，恢复任务也获取最新时间。宿主本地工具 `agent_calculate_datetime` 负责日期偏移、周定位和时区转换；模型只理解意图，不自行算日期。用户指定时区优先，完整时刻返回带偏移的 ISO 8601；仅日期不补零点，必要信息缺失或夏令时歧义需询问用户。没有新增 MCP 或模型调用。


### 业务 Skill

创建 Agent 时注入当前业务的技能名称和描述，通过 `agent_read_skill` 读取对应 `SKILL.md` 与技能目录中的参考文件。桌面构建包含技能目录。


### 执行状态流

`ActivityMiddleware` 使用框架的 `abefore_model` 和 `awrap_tool_call`，通过 `get_stream_writer()` 发送 `custom` 状态事件。模型请求前显示“模型思考中”，所有工具开始、结束、失败或暂停均报告状态与耗时。现有 `astream(messages/updates/custom)` 转发这些事件，桌面 SSE 输出状态提示；MCP 已返回的后台任务进度沿用现有展示。没有新增模型调用，也不展示模型内部思考内容。MCP 内部未上报的细分步骤无法自动显示。


### 发布上下文开销

Agent 接收发布预览时，将完整嵌套任务转换为摘要，相同成片与排期的平台合并。完整结果仍可由 MCP 的 `detailed=true` 查询。只读工具仅对超时和连接错误自动重试，参数与业务错误交给模型修正。工具仍全量注册，没有新增模型或 Token 预算限制。


### 上下文控制

优先读取当前模型由 LangChain 提供的 `model.profile.max_input_tokens`。若原生 Profile 缺失或未提供有效输入容量，在 `.env` 设置 `AGENT_MAX_INPUT_TOKENS` 为当前模型或实际部署支持的正整数容量；该值仅作缺省补充，保留 Profile 中其他能力字段。模型 Profile 是提供方集成内置的能力资料，不是向兼容接口实时探测容量。无法确定容量时明确报错，不使用固定 Token 阈值；仅查询检查点不要求模型容量。切换未知模型时需同步核对该配置。

`ContextEditingMiddleware` 的 `ClearToolUsesEdit` 在当前 LangChain 版本只接受整数阈值，因此按容量的 40% 计算；摘要直接使用原生 `trigger=("fraction", 0.6)`，保留最近 20 条消息。不改变工具保护名单、任务状态格式和检查点恢复协议。


上下文超过模型最大输入容量的约 40% 时，原生 `ContextEditingMiddleware` 配合 `ClearToolUsesEdit` 清理较早的配置、账号列表和诊断查询结果，保留最近 10 条工具结果及所有工具输入参数。仅白名单查询可清理，任务启动、进度、库存产物、素材登记、发布回执、技能及交互结果均排除，新工具默认受保护。裁剪只修改当前模型请求的消息副本，不删除检查点和业务日志，也不额外调用模型。

上下文达到模型最大输入容量的约 60% 时，`SummarizationMiddleware` 使用当前模型总结历史，保留最近 20 条消息；摘要明确保留任务标识、路径、发布回执和不确定操作，摘要会产生模型调用。摘要按检查点历史判断阈值，先于模型请求裁剪执行；两级阈值随当前模型容量计算，Token 使用量由框架近似估算，未包含完整系统提示词及工具定义，并非模型窗口的硬上限。工具原始回执继续保存在业务日志中。工具 Schema 保留参数描述、默认值和校验约束；所有业务工具仍注册。

框架切换后旧线程检查点需要新建任务；已有业务产物、调用回执和长期偏好保留。

Agent 的 MCP 接入使用官方 `langchain-mcp-adapters`：`MultiServerMCPClient.session` 保持 stdio 长连接，`load_mcp_tools` 负责工具发现、Schema 及多模态结果转换。业务拦截器仅处理后台轮询等待、发布预览摘要和图片附件；结构化回执从 Adapter 的工具产物读取。独立命令行脚本继续使用 `media_factory_mcp.client.ProjectMCP`。

接入方式参考 [LangChain 官方 MCP Adapter](https://github.com/langchain-ai/langchain-mcp-adapters)，使用显式会话加载工具，避免每次调用重新启动 stdio 服务。

原生裁剪配置参考 [LangChain ContextEditingMiddleware](https://reference.langchain.com/python/langchain/agents/middleware/context_editing/ContextEditingMiddleware)。

工具执行异常与 Journal 状态在同一边界处理：`ToolException` 和只读异常记为完成，副作用执行异常保留不确定状态，框架中断直接传播。这里保留自定义捕获，避免拆为 `ToolErrorMiddleware` 后额外传递回执状态；只读自动重试继续由内层 `ToolRetryMiddleware(on_failure="error")` 执行。
