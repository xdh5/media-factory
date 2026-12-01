"""财经 MCP 服务名称和使用说明。"""

SERVER_NAME = "media-factory-finance"
SERVER_INSTRUCTIONS = """先用 finance_get_config 读生产配置。写作前用 finance_list_writing_cases 看标题选一篇，再用 finance_get_writing_case 读全文；案例库直接存数据库。作者用 finance_manage_authors 管理；库存和弃稿统计用 finance_get_inventory 查询。
采集调用 finance_start_collection。按待审回执的提示筛主题、校对原稿，再按统一改写提示词保留原稿论证、例子、信息量与顺序，调整表达并定稿，再用 finance_finalize_collection 提交整批；有 continuation 就继续审核。未使用旧稿可用 finance_manage_drafts 补定稿。
预先给稿件生图时，用 finance_manage_storyboard_images(aweme_id) 领取图片任务和参考图；生成后以 image_paths 提交同一工具，上传 R2 并登记。GitHub Runner 直接下载远端图片。
定稿入库后用 finance_manage_cover 领取封面任务，宿主参考样图分别生成含文字的4:3横版、3:4竖版和16:9宽屏封面，验字后以 image_paths 同时提交 landscape、portrait、widescreen 三版上传 R2。生产直接下载已登记封面，不代码叠字。
制作前确认北京时间计划发布日期，确保定稿、三版封面和全部分镜图片已经登记。调用 finance_start_production(publish_date, content_part) 一次启动完整生产，同一日期和分片重复启动复用正在执行的任务。
工作流读取定稿并从 R2 下载分镜图片，自动完成配音、图片运镜、字幕、长短视频合成与 R2 上传。用 finance_get_task(workflow_id=...) 查询直到 stage=completed，无需调用续跑工具。缺少分镜图片时生产失败，由宿主先生成并登记后重新启动；MCP 和工作流不调用生图模型。
财经抖音公开作品、统计指标与关联定稿用 finance_start_douyin_analysis 只读采集。
后台任务用 finance_get_task 查询生产 workflow_id；采集查询原 task_path，直至完成。宿主负责内容判断、生成和翻译，MCP 负责校验、专用语音和媒体处理。"""
