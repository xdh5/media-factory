"""从作者主页选取财经整理稿来源。"""

from mcp.types import ToolAnnotations
from media_analysis.services.list_author_works import AuthorWorksError, list_author_works
from tools.cloudflare.database.client import _request

from ..server import mcp
from ..services.authors import list_source_authors


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def analysis_list_rewrite_sources(per_author: int = 10) -> dict:
    """实时读取 D1 名单中每位作者的新视频，按发布时间倒序返回未登记候选。每人默认取最近 10 条，可扩大到 100 条。"""
    if not 1 <= per_author <= 100:
        raise ValueError("每位作者的候选数须在 1 到 100 之间")
    authors = list_source_authors()
    seen = set(_request("GET", "/v1/douyin-research/ids")["aweme_ids"])
    candidates, failures = [], []
    for author in authors:
        try:
            works = list_author_works(author["profile_url"], limit=per_author + 3)
        except AuthorWorksError as error:
            failures.append({"author": author["display_name"], "error": error.message})
            continue
        # 置顶作品也按实际发布时间排序。
        videos = sorted((work for work in works if work["is_video"] and work["published_at"]
                         and work["sec_user_id"] == author["sec_user_id"]),
                        key=lambda work: work["published_at"], reverse=True)
        for rank, work in enumerate(videos[:per_author], 1):
            if work["aweme_id"] in seen:
                continue
            seen.add(work["aweme_id"])
            candidates.append({
                "aweme_id": work["aweme_id"], "sec_user_id": author["sec_user_id"],
                "author_name": author["display_name"], "title": work["title"],
                "published_at": work["published_at"], "work_url": work["work_url"],
                "duration_seconds": work["duration_seconds"], "search_rank": rank,
            })
    candidates.sort(key=lambda work: work["published_at"], reverse=True)
    return {"author_count": len(authors), "candidates": candidates, "failures": failures}


@mcp.tool()
def analysis_save_rewrite_source(candidate: dict, transcript_raw: str, transcript_corrected: str) -> dict:
    """仅在需要入库时登记已选作品。传入候选原对象、转写原文和校对全文，整理后的正文另交财经 MCP。"""
    author = next((item for item in list_source_authors()
                   if item["sec_user_id"] == candidate["sec_user_id"]), None)
    if not author or candidate["work_url"] != f'https://www.douyin.com/video/{candidate["aweme_id"]}':
        raise ValueError("请使用作者库最新作品列表中的候选记录")
    if not transcript_corrected.strip():
        raise ValueError("校对全文不能为空")
    record = {
        "collection_code": "finance", "collection_name": "财经",
        "search_keyword": author["display_name"], "search_rank": candidate["search_rank"],
        "aweme_id": candidate["aweme_id"], "aweme_url": candidate["work_url"],
        "author_name": author["display_name"], "caption": candidate["title"],
        "published_at": candidate["published_at"], "transcript_raw": transcript_raw,
        "transcript_corrected": transcript_corrected,
    }
    return _request("POST", "/v1/douyin-research/commit", body={"records": [record]})
