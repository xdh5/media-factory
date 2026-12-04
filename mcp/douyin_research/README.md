# 抖音研究 MCP

管理抖音作者、采集作品原文，查询抖音、快手、B站和知乎热点。

| 工具 | 用途 |
| --- | --- |
| `finance_manage_authors` | 查看、添加和删除采集作者 |
| `finance_start_collection` | 获取单条链接或指定作者的指定条数并直接保存原文 |
| `douyin_research_get_task` | 查看作品下载、转写和入库进度；完成后读取原文、实际入库数量和失败原因 |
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

热点按平台原始顺序返回来源、时间、排名和热度，未提供的数值保留为空。榜单失败如实报错，不用缓存冒充当前热点。宿主负责判断四个平台的共同主题、受众适配和争议风险。

工具参数和返回字段以 MCP 工具说明及回执为准。正文写作和图片生成由宿主完成，MCP 只提供数据、校验和确定的业务操作。
