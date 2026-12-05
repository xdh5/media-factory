"""将已读取的抖音作品指标与财经定稿按发布记录关联。"""

from collections import Counter, defaultdict
from datetime import datetime

from tools.cloudflare.database.publication_records import list_publication_records
from tools.cloudflare.database.account_groups import list_publishing_account_groups

from workflows.finance.parameters import BEIJING_TIMEZONE
from media_factory_mcp.finance.infrastructure.collection import list_used_editorial_drafts


def _title_key(title: str) -> str:
    return "".join(title.split())


def _public_work_identity(work: dict) -> tuple[str, datetime]:
    return work["title"], datetime.fromisoformat(work["published_at"]).astimezone(BEIJING_TIMEZONE)


def match_douyin_drafts(works: list[dict]) -> dict:
    """关联传入的作品数据与财经定稿，不重新请求抖音指标。"""
    records = list_publication_records(business_line="finance", platform="douyin")
    accounts = list_publishing_account_groups(business_line="finance")["members"]
    account_ids = {row["platform_account_id"] for row in accounts
                   if row["platform"] == "douyin" and row["display_name"] == "finance"}

    records_by_id = defaultdict(list)
    records_by_title_date = defaultdict(list)
    for record in records:
        if record["status"] not in {"published", "scheduled"}:
            continue
        if record["external_id"]:
            records_by_id[record["external_id"]].append(record)
        if record["account_id"] in account_ids:
            date = datetime.fromisoformat(record["publish_at"]).astimezone(BEIJING_TIMEZONE).date()
            records_by_title_date[(_title_key(record["title"]), date)].append(record)

    title_dates = Counter((_title_key(title), published_at.date())
                          for title, published_at in map(_public_work_identity, works))
    matched_works = []
    publications = {}
    for work in works:
        work_id = str(work["work_id"])
        title, published_at = _public_work_identity(work)
        exact = records_by_id[work_id]
        title_date = (_title_key(title), published_at.date())
        same_title_and_date = records_by_title_date[title_date]
        candidates = exact or same_title_and_date
        match_type = "work_id" if exact else "title_and_beijing_date"
        distinct = {(record["publication_id"], record["content_part"]): record for record in candidates}
        match_status = "publication_missing"
        if len(distinct) > 1 or (not exact and same_title_and_date and title_dates[title_date] > 1):
            match_status = "publication_ambiguous"
        elif len(distinct) == 1:
            publications[work_id] = next(iter(distinct.values()))
            match_status = "draft_missing"
        matched_works.append({
            **work,
            "script": None,
            "match_status": match_status,
            "publication_match": match_type if work_id in publications else None,
        })

    run_ids = sorted({record["run_id"] for record in publications.values()})
    editorials = defaultdict(list)
    for start in range(0, len(run_ids), 100):
        for draft in list_used_editorial_drafts(run_ids[start:start + 100]):
            editorials[(draft["run_id"], _title_key(draft["editorial"]["title"]))].append(draft)

    for row in matched_works:
        record = publications.get(row["work_id"])
        if record is None:
            continue
        candidates = editorials[(record["run_id"], _title_key(record["title"]))]
        if len(candidates) > 1:
            row["match_status"] = "draft_ambiguous"
        if len(candidates) != 1:
            continue
        draft = candidates[0]
        row["match_status"] = "matched"
        row["script"] = {
            "source_aweme_id": draft["aweme_id"],
            "run_id": record["run_id"],
            "content_part": record["content_part"],
            "editorial": draft["editorial"],
        }

    return {
        "account_group": "finance",
        "public_works": len(matched_works),
        "matched_scripts": sum(row["match_status"] == "matched" for row in matched_works),
        "works": matched_works,
    }
