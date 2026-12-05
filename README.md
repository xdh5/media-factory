# Media Factory

Media Factory 用于制作和发布财经、语言学习和动漫视频。宿主 Agent 负责内容判断、文案、分镜与生图，MCP 负责校验、媒体处理、任务状态和产物交付。财经使用已入库分镜图片完成视频生产，语言学习支持词包复用，动漫支持本地制作和 GitHub Runner 发布。

## 快速开始

运行环境使用 Docker，Python、依赖和 FFmpeg 均由镜像提供。Python 依赖声明在 `pyproject.toml`，由 `uv.lock` 固定。

```powershell
git submodule update --init --recursive
Copy-Item -LiteralPath .env.example -Destination .env
docker build -t media-factory .
```

`integrations/media-publisher` 是 [Publisher 独立仓库](https://github.com/xdh5/media-publisher) 的 Git 子模块。Publisher 代码在其仓库提交，Factory 记录所使用的提交版本。克隆时可使用 `git clone --recurse-submodules`；拉取 Factory 更新后运行上述子模块初始化命令。

项目 MCP 源码位于 `mcp/`，由 `pyproject.toml` 映射为 Python 包 `media_factory_mcp`。修改业务代码、提示词、技能或资源后重新构建 Docker 镜像。

依赖变更后，在仓库目录中用 uv 容器更新 `uv.lock`，并提交 `pyproject.toml` 和 `uv.lock`：

```powershell
docker run --rm -v "${PWD}:/workspace" -w /workspace media-factory uv lock
```

首次创建 `.env` 后按所用业务填写凭据。MCP 使用 stdio，工具客户端可按需注册下列入口。

| 业务 | 启动命令 |
| --- | --- |
| 财经 | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.finance` |
| 语言学习 | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.language_learning` |
| 动漫 | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.anime` |
| [统一发布](mcp/publishing/README.md) | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.publishing` |
| 媒体分析 | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_analysis.mcp.server` |
| 抖音研究作者 | `docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.douyin_research.server` |


工作区包含两个发行包：`media-factory` 提供业务工具、采集接口、Agent、MCP 和生产命令；`media-publisher-python` 提供发布适配。包内静态资源与可写工作目录分离。

运行工作目录通过启动进程的 `MEDIA_FACTORY_WORKSPACE` 指定，默认使用当前目录；相对路径按启动目录解析。生产缓存、成片和临时文件写入该目录的 `cache/`。字体、音乐、模板、提示词和技能通过已安装发行包定位，不从工作目录读取。

```powershell
$env:MEDIA_FACTORY_WORKSPACE = "D:\MediaFactory"
```

本地 Docker 镜像包含 Python、FFmpeg、已安装的业务包和包内媒体资源。需要 Agent CLI 时加 `--build-arg INSTALL_AGENT=true`。浏览器发布使用 Publisher 的 Electron 运行环境。

```powershell
docker build -t media-factory .
docker run --rm -it --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory
```

## 项目结构

| 目录 | 职责 |
| --- | --- |
| `workflows/` | 财经与语言学习共用的业务流程，供 MCP 和 GitHub 调用 |
| `mcp/` | 业务工具入口、工作流与后台任务 |
| `tools/` | 可复用的媒体处理、数据读写和发布适配 |
| `tools/video/` | 素材下载、字幕、语音合成、图片转视频和静态资源 |
| `tools/cloudflare/` | 数据库读写和 R2 文件存储 |
| `tools/publishing/` | MCP 和 GitHub Actions 共用的查重、账号预检、素材准备、发布与回执保存 |
| `tools/paths.py` | 工作区、数据、缓存和媒体资源路径 |
| `agent/`、`.agents/skills/` | Agent 运行时与业务技能 |
| `integrations/` | 随主仓库维护的发布器源码 |
| `ops/` | GitHub Runner、Cloudflare Worker 及运维入口 |
| `tools/video/static/` | 字体、音乐和音效 |

Agent 执行记录放在 `agent/data/`，媒体分析资料放在 `integrations/media-analysis/data/`。生产中间文件在 `cache/`，成片在 `cache/output/`，临时文件在 `cache/tmp/`。运行数据不提交到 Git。

## 延伸说明

- [财经视频制作](workflows/finance/README.md)
- [媒体分析 MCP：作者、采集与四平台热点](integrations/media-analysis/README.md)
- [Agent 使用说明](agent/README.md)
- [生产与部署运维](ops/README.md)

## 许可证

主仓库使用 [MIT 许可证](LICENSE)。采集工具使用 MIT，发布器源码保留 GPL-2.0-only 许可证。

财经与语言学习的生产参数分别维护在各自 workflow 的配置模块中。语言学习工作流由 `workflows/language_learning/workflow.py` 编排，入参与结果结构放在 `schemas.py`，制作步骤放在 `steps/`；外部存储接入和包内资源放在 `infrastructure/`，提示词放在独立 `prompts/`。MCP 和 GitHub 仅调用公共 workflow；公共任务执行、日期处理和媒体能力放在根目录 `tools/`，workflow 不导入 MCP 业务包。

Python 字节码缓存统一保存在工作目录的 `cache/pycache/`。Docker、MCP 和 GitHub Actions 已配置对应目录。

周生产镜像只安装基础生产与官方发布依赖，不包含 MCP 服务、采集、Agent、桌面或技能。自动任务调用与 MCP 相同的发布服务。MCP 使用 `--extra mcp`，动漫执行镜像使用独立 `anime` 目标。每个日期的语言成片交付 R2 后立即预约发布，已有成片仅补发缺少的平台。

媒体分析由独立子模块 [media-analysis](https://github.com/xdh5/media-analysis) 提供，源码和使用说明位于 `integrations/media-analysis/`。独立使用时在该仓库复制 `.env.example` 为 `.env`；Factory 使用时将同样配置填写到 `integrations/media-analysis/.env`。作者、采集原文与风格档案保存在各自工作目录，不依赖 Factory 数据库。
