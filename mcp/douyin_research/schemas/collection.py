"""宿主提交的采集审核结果。"""

from typing import Literal
from typing_extensions import NotRequired, TypedDict


class CopyReview(TypedDict):
    """单条原文的校对、广告审核与完整定稿。"""

    aweme_id: str
    kind: Literal["keep", "skip"]
    text: str
    reason: str
    ad_segments: NotRequired[list[str]]
    editorial: NotRequired[dict]
