"""通用发布执行错误。"""

class PublishMediaError(Exception):
    """发布操作未能完成。"""
    code = "PUBLISH_MEDIA_ERROR"

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.details = details or {}


class PublishAccountGroupError(PublishMediaError):
    """目标账号未配置或未通过检查。"""
    code = "PUBLISH_ACCOUNT_GROUP_ERROR"


class MediaPublisherCommandError(PublishMediaError):
    """Publisher 执行失败。"""
    code = "MEDIA_PUBLISHER_COMMAND_ERROR"
