# Codex 业务 Agent

项目通过 `codex app-server --listen stdio://` 接入官方 Codex 运行时。App Server 管理模型与工具循环、上下文压缩和持久化会话，直接启动业务 stdio MCP。Python 入口保存任务 ID 与 Codex thread ID 的对应关系，转发文本、工具事件及暂停请求。

## 本机运行

安装 Codex CLI 并完成 `codex login`，然后安装项目 Agent 依赖：

```powershell
uv sync --locked --no-editable --extra agent
uv run --locked --no-editable --extra agent python -m agent run finance-001 "查询认知稿件余量" --business finance
uv run --locked --no-editable --extra agent python -m agent status finance-001
uv run --locked --no-editable --extra agent python -m agent pause finance-001
uv run --locked --no-editable --extra agent python -m agent resume finance-001 --response "继续查询"
```

`--business` 支持动漫、认知内容、语言学习和发布；省略时向 Codex 提供全部业务 MCP 与技能入口，由模型判断。

默认使用 Codex 自身的模型、登录和服务商配置。`AGENT_CODEX_COMMAND` 指定 Codex 可执行文件，`AGENT_CODEX_MODEL` 可覆盖模型。自定义服务商需在 Codex 配置中设置，接口须符合 Codex 支持的 Responses 协议。百炼配置仅供项目既有业务 Runner 使用。

`--run-timeout` 默认 1800 秒。暂停通过 `turn/interrupt` 中断本轮；恢复调用 `thread/resume` 并开始新一轮，模型先核对既有业务回执。超时或连接异常后使用同一任务 ID 恢复。媒体后台进程与 Codex 会话生命周期独立，恢复会话不等于恢复媒体计算进程。

Codex 历史保存在其 `CODEX_HOME`；任务映射保存在 `agent/data/checkpoints.sqlite`。本入口按用户任务直接执行，使用完整文件权限和 `approvalPolicy=never`；需要人工处理的平台步骤由模型报告。工具事件转发不包含内部推理。

## Docker

```powershell
docker build --build-arg INSTALL_AGENT=true -t media-factory-agent .
docker run --rm --env-file .env -v "${PWD}/agent/data:/app/agent/data" -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" -v "${HOME}/.codex:/root/.codex" media-factory-agent python -m agent run finance-001 "查询稿件余量" --business finance
```

Agent 镜像安装固定版本的 Codex CLI。容器需挂载持久化 Codex 配置与登录目录；其中配置引用的路径应在容器内有效。生产与发布继续使用业务 MCP 凭据及系统依赖。

协议依据：[官方 App Server 文档](https://developers.openai.com/codex/app-server)。
