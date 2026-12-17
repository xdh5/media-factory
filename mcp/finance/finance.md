# 财经整理稿

按 [财经原稿整理](../../.agents/skills/rewrite-finance-copy/SKILL.md) 选稿、校对和定稿。宿主处理内容，MCP 校验和保存。

1. 用 `finance_get_config` 读取配置。登记来源后用 `finance_manage_drafts` 保存正文、长短标题、文字分镜、搜索词和字幕分屏。
2. 用 `finance_manage_cover` 领取并登记竖版和横版写实封面。
3. 用 `finance_start_production` 制作实拍长视频，用 `finance_get_task` 跟进进度。周任务只领取已登记两张封面的整理稿。
4. 用 `finance_get_inventory` 查看库存和生产计划。作者档案查询独立于选稿。
