# 财经 MCP

提供原创写作、原稿整理、作者风格和财经视频制作。作者名单使用 [Factory 抖音研究 MCP](../douyin_research/README.md)，作品获取和热点查询使用[媒体分析 MCP](../../integrations/media-analysis/README.md)。通过 `python -m media_factory_mcp.finance` 启动。

原创新闻资料通过媒体分析 MCP 的 `news_search` 获取，传入热榜 `title` 原文并执行返回的搜索步骤。检索后仍没有对应报道或关键材料不足时，财经选题流程换下一个符合定位且通过去重的热点。用户指定主题时沿用主题，并说明实际缺少的资料。

| 工具 | 职责 |
| --- | --- |
| finance_get_config | 生产配置 |
| finance_manage_drafts | 读取、保存未使用稿件，或用 create 新增宿主原创定稿 |
| finance_manage_cover | 三版封面任务和登记 |
| finance_manage_storyboard_images | 分镜生图任务和登记 |
| finance_start_production | 配音、合成与交付 |
| finance_get_task / finance_get_inventory | 任务进度与库存 |
| finance_manage_author_styles | 读取 D1 作者风格及财经写作上下文 |

工具在workflows按业务组合services及既有工作流；实际工具以注册清单为准。内部提示和校验函数保留为业务实现，不单独暴露。公共规则放在 config/server.py，具体交互见项目 write-finance-copy、rewrite-finance-copy 和 produce-finance-video 技能。

原稿整理使用 `rewrite-finance-copy` 和 `editorial-rewrite.md`，已有来源稿用 `finance_manage_drafts(action="save")` 按原标识保存。两种技能共用 [定稿与配图](prompts/editorial-finalize.md)。

原创预制稿由宿主按技能从四平台热点中自主择优选题，任一平台的合适热点均可入选，无需四平台共同上榜。核对近14天实际发布记录，再按蒸馏作者档案原创写作并生成定稿字段。原创时采集内容仅作为真实素材和风格样本，入库时统一校验。制作直接使用定稿，分镜、翻译、重点句和章节由宿主生成。MCP 不调用外部通用模型；语音合成与转写保留。GitHub Runner 在 MCP 外的既有模型调用独立保留。后台任务通过 finance_get_task 跟进至完成。

新增原创稿使用 `finance_manage_drafts(action="create", records=[{"editorial": 完整定稿}])`。正文 `article` 按自然段保存。独立设计的 `storyboard` 每行填写 `台词|画面描述|搜索关键词`，每镜最多60字，台词按顺序拼接须与正文一致（忽略空白）。短视频选段使用从1开始的镜头编号。待分镜稿标记 `storyboard_status=pending`，暂不填写短视频选段，分镜完成后用 `save` 保存完整定稿并移除待处理标记。宿主提供配音配置、发布文案和创作记录，服务按正文生成 `original-` 前缀标识，来源记为宿主原创，作品链接留空；保存不占用稿件。后续封面、分镜图片登记和 GitHub 生产复用现有入口，不需要抖音采集回执。



## 作者风格

媒体分析 MCP 准备作者蒸馏样本并保存分析产物，抖音研究 MCP 将完整档案、分析报告、写作技能和默认作者设置保存到 Cloudflare D1。原创写作从 D1 读取指定或默认作者，不依赖本地风格目录，再提供正文与标签要求。

原创标签沿用同一作者的原始依据，缺少标签样本或跨平台迁移时如实说明证据范围。
