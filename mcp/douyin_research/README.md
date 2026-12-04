# 抖音研究 MCP

管理抖音作者、采集作品原文，查询抖音、快手、B站和知乎热点。

| 工具 | 用途 |
| --- | --- |
| `finance_manage_authors` | 查看、添加和删除采集作者 |
| `finance_start_collection` | 采集单条链接、指定作者的指定条数，或继续原任务 |
| `douyin_research_get_task` | 查询采集任务和待审原文 |
| `finance_finalize_collection` | 保存审核结果和定稿，按配额继续采集 |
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

按作者采集时指定一位作者的主页和条数，按最新作品优先、去重采集，作者无需预先加入名单。宿主阅读全文、校对广告和原文后提交审核；未达到条数时继续跟进原作者的任务，候选用尽时报告实际完成数。

热点按平台原始顺序返回来源、时间、排名和热度，未提供的数值保留为空。榜单失败如实报错，不用缓存冒充当前热点。宿主负责判断四个平台的共同主题、受众适配和争议风险。

工具参数、返回字段和审核要求以 MCP 工具说明及回执为准。正文写作和图片生成由宿主完成，MCP 只提供数据、校验和确定的业务操作。
