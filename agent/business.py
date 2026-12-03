"""媒体业务范围与技能入口。"""

from tools.runtime_profile import publishing_enabled

BUSINESSES = {
    "anime": ("动漫", ("anime",), ("produce-anime-video",)),
    "finance": ("认知内容", ("finance",), ("collect-finance-copy", "produce-finance-video")),
    "language_learning": ("语言学习", ("language_learning",), (
        "produce-language-learning-pack", "produce-language-learning-video")),
    "publishing": ("发布", ("publishing", "anime"), (
        "publish-finance", "publish-korean", "publish-anime-youtube")),
}
if not publishing_enabled():
    del BUSINESSES["publishing"]
