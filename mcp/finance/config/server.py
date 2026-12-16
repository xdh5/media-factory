"""财经 MCP 服务名称和使用说明。"""

SERVER_NAME = "media-factory-finance"
SERVER_INSTRUCTIONS = """先用 finance_get_config 读生产配置。根据用户意图选择技能。只要稿件时交付自然分段的正文。库存用 finance_get_inventory 查询。
原创使用 write-finance-copy。按指定主题或四平台热点选题，核对近14天发布记录。用媒体分析 MCP 的 news_search 按热榜原标题检索报道。用 finance_manage_author_styles 的 write 读取 D1 作者档案和正文要求，缺少档案先蒸馏。按 editorial-write 原创，单独按 review_instructions 顺稿。新增原创稿使用 finance_manage_drafts 的 create。
整理已有原稿使用 rewrite-finance-copy。直接按 editorial-rewrite 清理单人独白，不套用原创选题、作者蒸馏或原创顺稿步骤。已有来源稿按原 aweme_id 使用 finance_manage_drafts 的 save。
完整预制按 editorial-finalize 独立制作分镜、发布文案和图片。MCP 只存取和校验，不调用生成模型。
预先给稿件生图时，用 finance_manage_storyboard_images(aweme_id) 领取图片任务和参考图；生成后以 image_paths 提交同一工具，上传 R2 并登记。GitHub Runner 直接下载远端图片。
定稿入库后用 finance_manage_cover 领取封面任务，宿主参考样图分别生成含文字的4:3横版、3:4竖版和16:9宽屏封面，验字后以 image_paths 同时提交 landscape、portrait、widescreen 三版上传 R2。生产直接下载已登记封面，不代码叠字。
制作前确认北京时间计划发布日期，确保定稿、三版封面和全部分镜图片已经登记。调用 finance_start_production(publish_date, content_part) 一次启动完整生产，同一日期和分片重复启动复用正在执行的任务。
工作流读取定稿并从 R2 下载分镜图片，自动完成配音、图片运镜、字幕、长短视频合成与 R2 上传。用 finance_get_task(workflow_id=...) 查询直到 stage=completed，无需调用续跑工具。缺少分镜图片时生产失败，由宿主先生成并登记后重新启动；MCP 和工作流不调用生图模型。
后台任务用 finance_get_task 查询生产 workflow_id，直至完成。宿主负责内容判断、生成和翻译，MCP 负责校验、专用语音和媒体处理。"""
