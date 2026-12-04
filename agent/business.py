"""媒体业务范围与技能入口。"""

from media_factory_mcp.infrastructure.runtime_profile import publishing_enabled

BUSINESSES = {
    "anime": ("动漫", ("anime",), ("produce-anime-video",)),
    "finance": ("认知内容", ("finance", "douyin_research"), ("collect-finance-copy", "produce-finance-video")),
    "douyin_research": ("抖音研究", ("douyin_research",), ()),
    "language_learning": ("语言学习", ("language_learning",), (
        "produce-language-learning-pack", "produce-language-learning-video")),
    "publishing": ("发布", ("publishing", "anime"), (
        "publish-finance", "publish-korean", "publish-anime-youtube")),
}
if not publishing_enabled():
    del BUSINESSES["publishing"]
