# 抖音研究 MCP

管理抖音作者、获取作品，提供多站点下载和视频文字转写，查询四个平台热点。

| 工具 | 用途 |
| --- | --- |
| `finance_manage_authors` | 查看、添加和删除采集作者 |
| `finance_start_collection` | 获取指定抖音作者的指定条数并保存研究原文 |
| `douyin_research_download_video` | 下载多站点视频，返回本地视频路径 |
| `douyin_research_transcribe_video` | 转写本地音视频，提供校对要求并保存宿主修正的错别字和标点 |
| `finance_start_douyin_analysis` | 读取自己抖音账号的作品和平台原始指标 |
| `douyin_research_prepare_author_style` | 准备指定作者的完整样本与蒸馏要求 |
| `douyin_research_manage_author_styles` | 在本地保存、读取蒸馏结果并选择默认作者 |
| `douyin_research_get_style_alchemy_reference` | 读取风格蒸馏方法和写作技能模板 |
| `douyin_research_get_task` | 查看后台进度，完成后读取视频路径、文字或作者作品获取结果 |
| `hotspots_get_douyin` | 抖音热搜榜 |
| `hotspots_get_kuaishou` | 快手首页热榜 |
| `hotspots_get_bilibili` | B站热搜词榜 |
| `hotspots_get_zhihu` | 知乎热榜 |

按根目录说明安装依赖和环境配置后启动：

```powershell
python -m media_factory_mcp.douyin_research
```

或使用项目镜像：

```powershell
docker run --rm -i --env-file .env -v "${PWD}/data:/app/data" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.douyin_research
```

按作者采集时指定一位作者的主页和条数，按最新作品优先、去重采集，作者无需预先加入名单。选定作品下载、转写后直接保存到抖音研究分类，保留未校听标记；失败和数量不足如实报告，不自动补抓其他作品。

独立下载支持抖音、快手、B站、微博、小红书、YouTube、TikTok和视频号，沿用现有下载器的网络和授权配置，只保存视频。需要文字时，再把视频路径交给转写工具。

自己的账号指标使用项目创作者授权，只读取当前登录账号的公开作品和平台原始数据。需要关联财经定稿时，将结果交给财经 MCP。通过研究任务查询工具读取进度和结果；授权失效时提示更新，不读取 Publisher 会话，不下载或转写作品。

转写使用现有专用语音识别服务，先保存识别原文，再由宿主按返回要求修正错别字和标点，提交同一工具保存校对正文；原文保留，校对提交不会重复识别。独立下载和转写均不写数据库。

热点按平台原始顺序返回来源、时间、排名和热度，未提供的数值保留为空。榜单失败如实报错，不用缓存冒充当前热点。宿主负责判断四个平台的共同主题、受众适配和争议风险。

工具参数和返回字段以 MCP 工具说明及回执为准。正文写作和图片生成由宿主完成，MCP 只提供数据、校验和确定的业务操作。

作者风格由宿主阅读完整样本后提炼，MCP 校验来源和引用。结果保存在本地 `data/douyin_research/author-styles/`：每位作者包含分析报告、风格档案、写作技能和来源元数据，默认作者另存本地配置。财经写作直接读取这些本地文件。

蒸馏方法来自随包保存的 Style Alchemy，版本与 MIT 许可保存在 `prompts/style-alchemy/`。作者档案与样本不进入 Git。
