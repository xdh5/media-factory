"""将抖音作品与各业务线的抖音发布记录关联。"""

from collections import Counter, defaultdict
from datetime import datetime

from tools.cloudflare.database.publication_records import list_publication_records
from tools.publishing.production_dates import BEIJING_TIMEZONE


def _title_key(title: str) -> str:
    return "".join(title.split())


def _work_identity(work: dict) -> tuple[str, datetime]:
    return work["title"], datetime.fromisoformat(work["published_at"]).astimezone(BEIJING_TIMEZONE)


def match_douyin_publications(works: list[dict]) -> dict:
    """按作品 ID 优先、标题与北京时间日期其次匹配所有业务线的抖音发布记录。"""
    records = list_publication_records(platform="douyin")
    records_by_id = defaultdict(list)
    records_by_title_date = defaultdict(list)

    for record in records:
        if record["status"] not in {"published", "scheduled"}:
            continue
        if record["external_id"]:
            records_by_id[record["external_id"]].append(record)
        date = datetime.fromisoformat(record["publish_at"]).astimezone(BEIJING_TIMEZONE).date()
        records_by_title_date[(_title_key(record["title"]), date)].append(record)

    title_dates = Counter((_title_key(title), published_at.date())
                          for title, published_at in map(_work_identity, works))
    matched_works = []
    for work in works:
        work_id = str(work["work_id"])
        title, published_at = _work_identity(work)
        exact = records_by_id[work_id]
        title_date = (_title_key(title), published_at.date())
        same_title_and_date = records_by_title_date[title_date]
        candidates = exact or same_title_and_date
        match_type = "work_id" if exact else "title_and_beijing_date"
        distinct = {(record["publication_id"], record["content_part"]): record for record in candidates}

        match_status = "publication_missing"
        publication = None
        matched_by = None
        if len(distinct) > 1 or (not exact and same_title_and_date and title_dates[title_date] > 1):
            match_status = "publication_ambiguous"
        elif len(distinct) == 1:
            publication = next(iter(distinct.values()))
            match_status = "matched"
            matched_by = match_type

        matched_works.append({
            "work": work,
            "match_status": match_status,
            "matched_by": matched_by,
            "publication": publication,
        })

    return {
        "work_count": len(matched_works),
        "matched_count": sum(row["match_status"] == "matched" for row in matched_works),
        "works": matched_works,
    }
