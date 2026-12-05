# Cloudflare D1 数据接口

本 Worker 是各业务 MCP 访问 D1 的唯一入口。D1 保存：

- `topic_history`
- `language_learning_words`
- `publication_records`：记录财经和语言学习内容在各具体平台的标题、发布方式和精确发布时间
- `publishing_account_groups` / `publishing_account_group_members`：统一发布账号组与非敏感路由引用；不保存密码、Cookie、Token 或手机号凭据
- `production_outputs`：按北京时间计划发布日期记录财经和语言学习成片；明确区分本地 MCP 与 GitHub Workflow 来源
- `douyin_research_contents`
- `douyin_research_collections`
- `douyin_research_discoveries`
- `douyin_research_script_usage`
- `finance_source_authors`：抖音研究作者名单
- `finance_author_styles`：按作者账号标识保存风格档案、分析报告、写作 Skill 和样本来源指纹

发布记录把 media-publisher 视为连接器，最终平台细分为 YouTube、Facebook、Instagram、TikTok、快手、抖音、百家号、小红书、头条号和视频号。`publish_at` 保存带时区的完整 ISO 8601 日期时间：立即发布写实际发送成功时间，预约发布写预约时间。

通过 `GET /v1/finance-source-authors` 查询作者，`POST /v1/finance-source-authors` 添加或更新作者，`DELETE /v1/finance-source-authors` 删除作者。通过 `POST /v1/finance-author-styles` 保存蒸馏结果，`author_id` 使用已登记作者的 `sec_user_id`；同一作者再次保存会更新档案。可通过 `GET /v1/finance-author-styles` 列出档案，或按 `author_id`、`default=1` 读取完整内容。

通过 `POST /v1/publication-records/commit` 幂等写入发布记录；数据库以业务线、生产批次、标题、平台、账号和分段作为稳定唯一键，同名内容在不同日期发布时各自保留记录，不允许外部任务 ID 变化造成重复记录，也不接受空账号。通过 `GET /v1/publication-records` 查询，可选按 `business_line`、`platform`、`publish_date` 和 `run_id` 过滤。补发去重按产物的 `run_id` 查询，不按实际发送日期查询。通过 `GET /v1/publishing-account-groups` 查询数据库账号组。

动漫账号组、频道身份和凭据引用由部署者配置；公共迁移仅初始化空的 `anime` 示例账号组，不预置个人频道。凭据只保存在部署环境的发布凭据文件。账号组、产物和发布记录接口均支持 `business_line=anime`。动漫即时发布按成片摘要和频道去重，成功后逐条写回发布记录。

通过 `POST /v1/production-outputs/commit` 幂等写入成片记录；通过 `GET /v1/production-outputs` 查询，可选按 `publish_date`、`business_line` 和 `source` 过滤；仅可通过 `DELETE /v1/production-outputs` 按精确记录 ID 清理已确认废弃的成片记录。`source=local_mcp` 保留 `local_path`，按需上传 R2 后补充 `r2_url`；`source=github_workflow` 只在 R2 交付成功后写入 `r2_url`，禁止保存 Runner 临时路径。

抖音研究 MCP 获取单条作品或指定作者的指定条数，下载、转写后直接写入研究分类。作品内容只存一份，分类和来源保存在 `douyin_research_discoveries`；原始转写不冒充校对稿，不生成财经定稿。

财经 MCP 通过 `POST /v1/douyin-research/scripts/reserve` 从“财经”分类随机选择未使用原稿并临时占用，保存改编稿后调用 `POST /v1/douyin-research/scripts/used` 标记为已使用。占用默认两小时后自动过期；全部稿件已使用时接口返回 `DOUYIN_SCRIPTS_EXHAUSTED`，禁止回退到重复稿件。

可通过 `GET /v1/douyin-research/scripts/stats?collection_code=finance&workflow=finance&reservation_minutes=120` 查询稿件总数、未使用数、有效占用数和已使用数。库存查询和看板读取会清理已到期的临时占用；后台每五分钟执行同样的清理。使用状态只有未使用、已占用和已使用；正文与分镜是否完成仍由生产前校验决定。

领取稿件时保存 `reservation_expires_at`。生产失败通过 `POST /v1/douyin-research/scripts/release` 按稿件、业务线及领取令牌归还；只删除临时占用，保留已使用记录。正在生产的任务每五分钟通过 `/v1/douyin-research/scripts/renew` 续期，任务退出后停止续期。进程被强制终止或宿主离线时，到期清理由 Worker 执行。恢复生产时会校验领取令牌，已归还或过期的稿件重新领取。

部署前需要：

1. 创建名为 `media-factory` 的 D1 数据库，把数据库 ID 写入 `wrangler.jsonc`。
2. 执行 `wrangler d1 migrations apply media-factory --remote`。
3. 为 Worker 设置秘密 `DATA_API_TOKEN`。
4. GitHub Pages 发布看板为公开只读页面。看板接口为 `GET /v1/dashboard/records`；下载使用 `POST /v1/dashboard/download`，浏览器提交数据库返回的 `url`，并直接接收 Worker 回源的 R2 流，不在页面内缓存完整视频。下载只允许数据库里已有且未过期的 `r2_url`，并以 `Content-Disposition: attachment` 强制保存文件。跨域读取仅允许 `https://xdh5.github.io`，响应不会返回本地路径、账号凭据或数据 API Token。

   日历支持 `date` 单日或 `from`、`to` 闭区间查询，排除 `anime`。每条成片返回 `platforms`，只包含该片应发账号组的平台：`en-zh` 走 `chinese`，`en-ko` 走 `korean`，财经走 `finance`。同时返回 `platforms_by_account_group` 与按业务线汇总的 `platforms_by_business_line`。动画独立使用 `GET /v1/dashboard/anime`，只返回发布成功的标题及平台链接，按同一成片聚合。看板把已发布和已预约的平台图标显示为彩色，未发送仍为灰色。看板改版不修改历史记录或数据库结构。
5. 部署 Worker，并把地址与相同令牌填入 MCP 宿主环境变量：
   - `CLOUDFLARE_DATA_API_URL`
   - `CLOUDFLARE_DATA_API_TOKEN`

当前目录只提供结构与接口实现，不会自动迁移或覆盖本地 SQLite 数据。
