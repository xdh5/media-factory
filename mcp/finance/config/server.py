"""财经 MCP 服务名称和使用说明。"""

SERVER_NAME = "media-factory-finance"
SERVER_INSTRUCTIONS = """先用 finance_get_config 读生产配置。整理稿按 rewrite-finance-copy 技能执行，保存时标记 source_kind="rewrite"。交付正文、长短标题、文字分镜和搜索词，使用 finance_manage_cover 仅登记 3:4 和 4:3 封面。不生成分镜图、头条号文章或微头条。以下选题、三版封面和视频制作流程仅适用于原创稿。
原创预制稿按write-finance-copy技能从四平台热点中自主择优选题，任一平台的合适热点均可入选，无需四平台共同上榜；完成近14天实际发布去重，再读取蒸馏作者档案，按editorial-write原创写作。作者名单使用Factory抖音研究MCP，作品采集和四平台热点使用独立媒体分析MCP；库存用 finance_get_inventory 查询。
作者风格由独立媒体分析MCP准备蒸馏，抖音研究MCP将档案、报告、写作技能和默认作者设置保存到 Cloudflare D1。财经写作前用finance_manage_author_styles的write读取 D1 指定或默认作者，按写作技能和档案生成正文与标签；没有档案先蒸馏。MCP只存取和校验，不调用生成模型。
新闻检索把热榜title原文交给媒体分析MCP的news_search，按返回步骤取资料；完成检索仍没有对应报道或材料不足时，换下一个符合频道定位且通过去重的热点。用户指定主题时保留主题并说明缺少的资料。
正文完成后由宿主按写作上下文的review_instructions单独执行口播顺稿检查，发现问题直接修改并重新通读；通过后再生成配套内容和入库。检查说明留在创作记录。
预先给稿件生图时，用 finance_manage_storyboard_images(aweme_id) 领取图片任务和参考图；生成后以 image_paths 提交同一工具，上传 R2 并登记。GitHub Runner 直接下载远端图片。
定稿入库后用 finance_manage_cover 领取封面任务，宿主参考样图分别生成含文字的4:3横版、3:4竖版和16:9宽屏封面，验字后以 image_paths 同时提交 landscape、portrait、widescreen 三版上传 R2。生产直接下载已登记封面，不代码叠字。
制作前确认北京时间计划发布日期，确保定稿、三版封面和全部分镜图片已经登记。调用 finance_start_production(publish_date, content_part) 一次启动完整生产，同一日期和分片重复启动复用正在执行的任务。
工作流读取定稿并从 R2 下载分镜图片，自动完成配音、图片运镜、字幕、长短视频合成与 R2 上传。用 finance_get_task(workflow_id=...) 查询直到 stage=completed，无需调用续跑工具。缺少分镜图片时生产失败，由宿主先生成并登记后重新启动；MCP 和工作流不调用生图模型。
后台任务用 finance_get_task 查询生产 workflow_id，直至完成。宿主负责内容判断、生成和翻译，MCP 负责校验、专用语音和媒体处理。"""
