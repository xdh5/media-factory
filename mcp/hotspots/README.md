# 🔥 热点 MCP

读取四个平台的公开榜单，为选题提供带来源的热点词条。

| 工具 | 榜单 |
| --- | --- |
| `hotspots_get_xiaohongshu` | 小红书搜索热榜 |
| `hotspots_get_kuaishou` | 快手首页热榜 |
| `hotspots_get_douyin` | 抖音热搜榜 |
| `hotspots_get_bilibili` | B站热搜词榜 |

## 🚀 启动

按根目录说明安装 MCP 依赖，再注册标准输入输出服务：

```json
{
  "mcpServers": {
    "hotspots": {
      "command": "uv",
      "args": ["run", "--directory", "你的仓库绝对路径", "--locked", "--no-editable", "--no-dev", "python", "-m", "media_factory_mcp.hotspots"]
    }
  }
}
```

使用已有项目 Docker 镜像也可以启动：

```powershell
docker run --rm -i media-factory python -m media_factory_mcp.hotspots
```

## 📊 参数与结果

四个工具均接收 `limit`，默认为50，范围为1～100；平台不足指定条数时返回实际数量。B站数据源最多提供50条。按平台返回顺序截取，不重新计算热度排名。快手置顶内容保留在榜单中，并用 `tag` 标明。

结果包含平台、榜单类型、来源地址、UTC采集时间、完整榜单数量 `total`、实际返回数量 `returned` 和 `items`。每条包含 `rank`、`id`、`title`、`hot`、`hot_text`、`url`、`tag`；未提供的热度为 `null`。`hot`统一数字单位，`hot_text`保留原始表示。

## 💡 使用说明

获取榜单后，可以让 Agent 按情绪、关系、职场等方向筛选选题。热度按平台各自口径展示，不能直接跨平台比较；`fetched_at` 是本次采集时间。

平台限制访问或数据获取失败时，工具会返回错误。小红书可能因访问限制暂时无法获取。
