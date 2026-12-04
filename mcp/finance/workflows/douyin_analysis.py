"""将抖音研究结果关联到财经定稿的入口。"""

from ..services.douyin_performance import match_douyin_drafts


def finance_match_douyin_drafts(works: list[dict]) -> dict:
    """将已读取的抖音作品数据关联财经发布记录和定稿，只读查询数据库，不重新抓取指标。

    works传入抖音研究任务返回的完整result.works，每项须保留work_id、title和published_at。
    返回数据保留原始指标，增加script、match_status、publication_match以及匹配数量。
    先按作品ID匹配，再按标题和北京时间发布日期匹配；有歧义的作品保留未匹配状态。
    """
    return match_douyin_drafts(works)
