# 📤 通用发布

从选成片到发布完成，一套工具处理账号检查、素材准备和发布记录。

| 工具 | 用来干什么 |
| --- | --- |
| `publishing_list_account_groups` | 查询 Cloudflare D1 中启用的账号组及成员 |
| `publishing_list_outputs` | 找已经做好的成片 |
| `publishing_list_publications` | 查以前发过什么、预约了什么 |
| `publishing_preview` | 看这次发什么、发给谁、什么时候发，标出重复内容 |
| `publishing_prepare_publications` | 跳过已发内容，检查全部账号，自动准备素材和发布清单 |
| `publishing_start_batch` | 开始发布或预约，每条成功后自动保存记录 |
| `publishing_batch_status` | 看任务进度、成功、跳过、记录保存情况和失败原因 |

先找成片和账号，需要核对时预览，再准备并开始发布。准备时自动下载缺失素材；平台需要公开链接时自动上传本地视频。全部目标账号通过检查后才传输素材和发布。

Factory 按平台并行发布，最多同时处理 4 项。同一平台按清单顺序执行，头条视频、文章和微头条共享一个队列。批次进度的 `active_requests` 列出正在处理的清单序号，回执按 `request_index` 对应原清单。浏览器页面连续 5 分钟无进展时结束该项，上传进度为 0% 时也按这一时限等待。

发布时间、文案、配图和平台选项由对应 Skill 确定。账号需要登录时使用 Publisher 的登录工具扫码或授权。部分发布失败也会保存已成功的记录。

账号组和成员统一从 Cloudflare D1 查询，查询失败时直接报告错误。Publisher 负责验证真实登录状态和授权。根目录 `.env` 配置数据库和素材存储。

```sh
python -m media_factory_mcp.publishing
```

## 小红书本机油猴发布

在浏览器所在电脑的项目根目录启动发布 MCP，在系统默认浏览器安装并启用 Publisher 油猴脚本。使用当前浏览器真实账号，无需账号组。小红书只填写视频、标题、话题和可选预约时间，其他选项保持网页默认值。预约留空立即发布。小红书预览和准备传 `use_recommended_hashtags=true` 时，清单省略 `hashtags`，由 1.8.0 及以上版本油猴脚本选择 4 个网页推荐话题。

| 工具 | 用途 |
| --- | --- |
| `publishing_xiaohongshu_preview` | 查询 D1 成片，默认按平台查重，指定账号时按账号查重 |
| `publishing_xiaohongshu_prepare` | 恢复待发视频，返回独立的 `plan_id` |
| `publishing_xiaohongshu_start` | 启动 Factory 本机服务并通过系统打开发布页，油猴自动领取并发布 |
| `publishing_xiaohongshu_status` | 查看油猴执行状态，隐藏连接令牌 |
| `publishing_xiaohongshu_stop` | 关闭本机服务并保留执行记录 |
| `publishing_xiaohongshu_sync` | 按计划补写网页成功回执，不重新发布 |
| `publishing_xiaohongshu_record` | 将平台核实通过的结果写入 D1 |

用户保证默认浏览器已登录，Factory 负责[本机任务服务和打开发布页](xiaohongshu.md)，小红书无需宿主预检或控制浏览器。仅在获得发布授权后启动服务，[Publisher 油猴脚本](../../integrations/media-publisher/docs/xiaohongshu-userscript.md)自动执行任务，五分钟未领取则关闭。后续调用沿用同一个 `plan_id`。批次结束后自动将成功提示作为网页回执写入 D1，检查 `receipt_ids` 和 `receipt_error`。结果不明时不要重发。
