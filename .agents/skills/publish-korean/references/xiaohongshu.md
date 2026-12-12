# 小红书发布韩语成片

用户保证系统默认浏览器已登录目标账号并启用油猴脚本。宿主不操作浏览器，不检查登录、账号、页面和脚本，不切换标签页。全程只调用本机发布 MCP。当前聊天未挂载工具时核实配置后使用项目 stdio 客户端连接 `media_factory_mcp.publishing`。

## 查询 Cloudflare 成片

调用 `publishing_xiaohongshu_preview`，按用户要求填写参数。

- `publish_date` 使用计划日期，`business_line` 固定为 `language_learning`。
- `content_kinds` 默认传 `["en-ko", "en-ko-quiz"]`，分别对应原版和问答版。只发其中一个时仅传对应版本。传 `split_kinds=["en-ko"]` 检查旧版两段完整性。
- 原版和问答版的预览与准备均默认传 `use_recommended_hashtags=true`，省略 `hashtags`。恢复旧批次时仅为未提交项重新生成清单，避免复用带定稿标签的旧清单。
- `publish_at` 默认传计划日期北京时间16:00的带时区时间，如 `2026-12-15T16:00:00+08:00`。默认时间已过或用户要求立即发布时传空值。用户指定预约时使用指定时间，已过期则停止并说明。

预览只读 D1。默认省略 `account_id`，按小红书平台、批次、作品标识和来源别名、分片查重。用户明确给出账号 ID 时可按账号查重，油猴仍使用当前网页账号。跳过已发布或预约项，缺少指定版本时报告并停止。标题超过二十个字符时按原意精简。

## 通过 Factory 下发任务

1. 仅在用户明确要求发布时执行。涉及其他平台时先完成其他平台的预检。调用 `publishing_xiaohongshu_prepare`，沿用预览参数。精简标题用 `titles` 按 `publication_id` 提供。工具复查 D1 并从 R2 恢复待发视频，返回 `blocked` 或 `skipped` 时报告原因并停止。
2. 核对准备清单的版本、分片、标题和时间，传 `plan_id` 调用 `publishing_xiaohongshu_start` 一次。Factory 启动本机服务并通过系统默认浏览器打开官方发布页。`open_requested` 仅表示是否发出了打开请求，以任务状态判断是否领取。若打开失败，提示用户按返回的地址打开发布页，不能重复启动。油猴自动领取并依次上传视频、填写标题、依次选取 4 个不同的网页推荐话题并核对插入结果、按需设置官方预约并提交，其他选项保持默认值。不得操作网页、粘贴连接地址或点击开始。
3. 用同一个 `plan_id` 调用 `publishing_xiaohongshu_status` 跟进。五分钟未领取时服务自动退出，提示用户更新[油猴脚本](https://raw.githubusercontent.com/xdh5/media-publisher/main/userscripts/xiaohongshu-publish.user.js)至 1.8.0 或以上，允许连接本机并刷新发布页。遇到登录、验证码或限制立即报告。需要停止传输时调用 `publishing_xiaohongshu_stop`，无法撤销已提交的笔记。
4. `observed_success` 只表示脚本观察到成功，报告平台提示及任务预约时间。`submitting`、`submitted`、`uncertain` 或页面重载时，保留状态并报告结果待核实。禁止重发结果不明的任务。再次发布同一内容前先比对本机历史任务，避免重复。

## 自动登记网页回执

批次结束时，Factory 只把 `observed_success` 写入 Cloudflare D1，预约使用计划时间，立即发布使用网页成功事件时间。等待 `closed_at` 后检查 `receipt_ids`。如果有 `receipt_error` 或需补录历史成功任务，使用原 `plan_id` 调用 `publishing_xiaohongshu_sync`，核对返回的记录。禁止为补回执再次发布。网页回执使用 `userscript_observed` 标识，账号和作品链接留空，按平台查重。

## 保存已核实回执

获得真实平台回执后，用核实结果替代网页回执。未取得回执时保留本地状态，不为核实结果接管浏览器。调用 `publishing_xiaohongshu_record`，传入同一个 `plan_id` 和核实结果数组 `results`。每项包含以下字段。

- `publication_id`、`content_part`：对应准备清单的 `record`，不得自行生成新标识。
- `account_id`：实际发布账号 ID，准备时指定了账号则须一致。
- `title`：实际提交并在平台核实的标题。
- `status`：平台确认已发布使用 `published`，已预约使用 `scheduled`。
- `publish_at`：带时区的完整时间，立即发布使用实际成功时间，预约使用平台保存的预约时间。
- `external_id`、`external_url`：真实作品 ID 或作品链接，至少有一项，不能填发布页地址。

登记工具使用现有 D1 回执接口，按小红书平台和当前真实账号保存，不运行发布。写入失败时保留本地核实结果并重试登记，不重新上传作品。最终按账号、原版或问答版、分片报告发布、预约、跳过、失败和回执保存情况。
