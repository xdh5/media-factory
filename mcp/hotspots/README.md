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

热度属于各平台自身口径，不能直接跨平台比较，也不等于搜索人数。采集时间不代表事件时间或平台更新时间，单次榜单不能证明持续升温。服务不保存榜单缓存，不筛选特定题材；主题归纳由宿主 Agent 完成。

## 🔌 数据来源

直接请求平台接口或解析公开网页，不需要部署 DailyHotApi，不使用 Publisher 账号、财经数据库或生成模型。平台风控、网络错误、结构变化和空榜单均明确报错。

小红书使用公开开源项目中的客户端请求头，可能因平台限制或签名失效而不可用。可通过进程环境变量 `HOTSPOTS_XIAOHONGSHU_HEADERS` 传入 JSON 对象，覆盖对应请求头；本机参数不要提交到仓库。HTTP成功但业务返回限制信息时，工具仍报错。

小红书请求头参考 [60s](https://github.com/vikiboss/60s/blob/main/src/modules/rednote.module.ts)，其许可保存在 [许可文件](infrastructure/LICENSE.txt)。
