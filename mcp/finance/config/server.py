"""财经 MCP 服务名称和使用说明。"""

SERVER_NAME = "media-factory-finance"
SERVER_INSTRUCTIONS = """先用 finance_get_config 读生产配置。预制稿统一按collect-finance-copy技能完成四平台热点筛选与近14天实际发布去重，再读取蒸馏作者档案，按editorial-write原创写作。作者管理、作品采集和四平台热点使用独立的抖音研究MCP；库存和弃稿统计用 finance_get_inventory 查询。
作者风格使用finance_prepare_author_style校验宿主本次提供的完整样本并领取Style Alchemy方法，由宿主分析后finance_manage_author_styles保存档案、报告与写作Skill。档案包含正文五维和有原始依据的tag_craft；写作前先用该工具action=write读取指定或默认作者，按返回Skill和档案写作，配套标签按metadata_instructions和同一作者话题规律定稿；没有档案先蒸馏。MCP只存取和校验，不调用生成模型。
预先给稿件生图时，用 finance_manage_storyboard_images(aweme_id) 领取图片任务和参考图；生成后以 image_paths 提交同一工具，上传 R2 并登记。GitHub Runner 直接下载远端图片。
定稿入库后用 finance_manage_cover 领取封面任务，宿主参考样图分别生成含文字的4:3横版、3:4竖版和16:9宽屏封面，验字后以 image_paths 同时提交 landscape、portrait、widescreen 三版上传 R2。生产直接下载已登记封面，不代码叠字。
制作前确认北京时间计划发布日期，确保定稿、三版封面和全部分镜图片已经登记。调用 finance_start_production(publish_date, content_part) 一次启动完整生产，同一日期和分片重复启动复用正在执行的任务。
工作流读取定稿并从 R2 下载分镜图片，自动完成配音、图片运镜、字幕、长短视频合成与 R2 上传。用 finance_get_task(workflow_id=...) 查询直到 stage=completed，无需调用续跑工具。缺少分镜图片时生产失败，由宿主先生成并登记后重新启动；MCP 和工作流不调用生图模型。
财经抖音公开作品、统计指标与关联定稿用 finance_start_douyin_analysis 只读采集，使用 Factory 的 DY_CREATOR_COOKIES 直接请求，不读取 Publisher 会话。
后台任务用 finance_get_task 查询生产 workflow_id 或复盘 task_path，直至完成。宿主负责内容判断、生成和翻译，MCP 负责校验、专用语音和媒体处理。"""
