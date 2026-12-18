"""财经 MCP 服务名称和使用说明。"""

SERVER_NAME = "media-factory-finance"
SERVER_INSTRUCTIONS = """财经只按 rewrite-finance-copy 技能整理抖音原稿。先用 finance_get_config 读取生产配置。
自动选稿从作者库最新作品中去重，也可直接使用用户指定的作品。宿主校对语音转写、清理推广内容、沿用原标题，为每镜只填一个 Pexels 英文搜索词，并准备语义分屏。
登记来源后用 finance_manage_drafts 保存 source_kind="rewrite" 的定稿。用 finance_manage_cover 领取并登记 3:4 和 4:3 两张写实封面。
制作长视频时调用 finance_start_production，指定计划日期、分片和原作品编号。工作流使用 Pexels 实拍视频，合成后上传 R2。调用 finance_get_task 跟进至完成。"""
