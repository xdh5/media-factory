"""媒体业务范围与技能入口。"""

from tools.runtime_profile import publishing_enabled

BUSINESSES = {
    "anime": ("动漫", ("anime",), ("produce-anime-video",)),
    "finance": ("认知内容", ("finance", "analysis", "douyin_research"), ("collect-finance-copy", "produce-finance-video", "analyze-finance-douyin")),
    "analysis": ("媒体分析", ("analysis", "douyin_research"), ("analyze-finance-douyin", "distill-finance-author-style")),
    "language_learning": ("语言学习", ("language_learning",), (
        "produce-language-learning-pack", "produce-language-learning-video")),
    "publishing": ("发布", ("publishing", "anime"), (
        "publish-finance", "publish-korean", "publish-anime-youtube")),
}
if not publishing_enabled():
    del BUSINESSES["publishing"]
