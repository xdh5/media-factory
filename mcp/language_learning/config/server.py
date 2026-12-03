"""语言学习 MCP 服务配置。"""

SERVER_NAME = "media-factory-language-learning"

SERVER_INSTRUCTIONS = """使用language_learning_get_context查询配置、库存主题和近期词库；传入北京时间计划发布日期publish_date可同时查询该日期的计划与成片。
制作词包依次使用prepare_pack、validate_pack_words、validate_pack_subject_sheet和commit_pack。词表校验返回主体图生成与定位提示词，切图返回整体验收提示词。宿主查看实际验收图后，在commit_pack中提交review结论；通过后上传十张透明主体图并入库。每包十个英语词，至少五个在最近一百天未使用。
视频制作使用start_production，从已验收词包完成拼卡、配音、合成和交付，再用poll_task查询同一任务。已有日期的效果重做使用start_existing_preview，宿主验收后用deliver_existing_preview交付。需要归还失败任务词包时使用release_pack。"""
