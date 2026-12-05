# 抖音研究 MCP

管理抖音研究作者，并保存对应的风格蒸馏结果。作者和风格档案都保存在 Cloudflare D1。

## 工具

| 工具 | 用途 |
| --- | --- |
| `analysis_manage_authors` | 查询、添加或删除抖音研究作者。添加时可传主页和显示名。 |
| `analysis_save_author_style_to_database` | 把媒体分析 MCP 生成的风格档案、分析报告和写作 Skill 存入对应作者记录。作者必须先加入名单。 |
| `analysis_match_douyin_publications` | 将抖音作品与数据库里的抖音发布记录匹配，不读取财经或其他业务的稿件。 |

风格蒸馏由[媒体分析 MCP](../../integrations/media-analysis/README.md)准备样本并完成；本 MCP 负责保存结果。

需要配置 `.env` 中的 `CLOUDFLARE_DATA_API_URL` 和 `CLOUDFLARE_DATA_API_TOKEN`。

启动：`python -m media_factory_mcp.douyin_research`。
