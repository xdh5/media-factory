"""语言学习自动任务：选择本业务的成片和时间，调用共用发布服务。"""
import asyncio

from tools.database.production_records import list_production_outputs
from tools.paths import PROJECT_CACHE_ROOT
from tools.production_dates import publish_date_from_run_id, normalize_publish_date
from workflows.language_learning.steps.files import current_language_outputs, WORKFLOW_ID, video_content_kind
from workflows.language_learning.infrastructure.languages import learning_mode, normalize_target_languages
from workflows.language_learning.parameters import VIDEO_FORMATS
from media_factory_mcp.publishing.services.account_routes import configured_account_routes
from media_factory_mcp.publishing.services.outputs import select_outputs, output_asset
from media_factory_mcp.publishing.services.publications import (
    check_publications, prepare_publications, execute_prepared_publications,
)


def _candidate(item: dict, route: dict) -> dict:
    """把本期成片与目标账号组成查重记录，原版与问答版各自保留标识。"""
    return {"business_line": WORKFLOW_ID, "run_id": item["run_id"], "publication_id": item["production_id"],
            "publication_id_aliases": item["publication_id_aliases"], "platform": route["platform"],
            "account_id": route["platform_account_id"], "content_part": int(item.get("content_part") or 1),
            "title": item["title"]}


def get_publish_plan(publish_date: str, target_languages: list[str]) -> dict:
    """检查成片并按本次实际账号查重，不使用其他账号的回执。"""
    normalized_date = normalize_publish_date(publish_date)
    selected = normalize_target_languages(target_languages)
    modes = [learning_mode(language) for language in selected]
    outputs = current_language_outputs(list_production_outputs(publish_date=normalized_date, business_line=WORKFLOW_ID))
    expected = {video_content_kind(mode, video_format) for mode in modes for video_format in VIDEO_FORMATS}
    has_output = any(row["content_kind"] in expected and row.get("r2_url") for row in outputs)
    targets = ["youtube", "tiktok", "instagram", "facebook"] if "en-zh" in modes else []
    publishable = select_outputs(outputs, ["en-zh", "en-zh-quiz"]) if targets else []
    routes = configured_account_routes("chinese", WORKFLOW_ID, targets) if publishable else []
    pending = check_publications([_candidate(item, route) for item in publishable for route in routes])["pending"]
    pending_targets = [target for target in targets if any(row["platform"] == target for row in pending)]
    run_id = publishable[0]["run_id"] if publishable else ""
    return {"publish_date": normalized_date, "target_languages": selected, "should_generate": not has_output,
            "should_resume_publish": has_output and bool(run_id) and bool(pending_targets),
            "existing_run_id": run_id, "pending_targets": pending_targets, "publish_targets": targets,
            "skip_reason": "所选语言已有成片" if has_output else "所选语言尚无成片"}


def _schedule_publication(run_id: str, targets: list[str] | None) -> dict:
    publish_date = publish_date_from_run_id(run_id)
    publish_at = f"{publish_date}T16:00:00+08:00"
    supported = ["youtube", "tiktok", "instagram", "facebook"]
    selected = list(dict.fromkeys(supported if targets is None else [value.strip().casefold() for value in targets]))
    if set(selected) - set(supported):
        raise ValueError("包含语言自动任务未配置的发布平台")
    if not selected:
        return {"success": True, "skipped": True, "reason": "没有待发布平台"}
    rows = current_language_outputs(list_production_outputs(publish_date=publish_date, business_line=WORKFLOW_ID))
    items = select_outputs(rows, ["en-zh", "en-zh-quiz"])
    if not items:
        raise ValueError("找不到本期中文学习成片")
    routes = configured_account_routes("chinese", WORKFLOW_ID, selected)
    entries = []
    for item in items:
        directory = PROJECT_CACHE_ROOT / "publishing" / run_id / item["content_kind"] / str(item["content_part"])
        video, assets = output_asset(item, directory)
        for route in routes:
            parameters = {"title": item["title"], "description": item.get("hashtags") or "",
                          "tags": item.get("hashtags") or "", "file": str(video),
                          "publication_id": item["production_id"], "creative_statement": "ai_generated"}
            if route["platform"] == "youtube":
                parameters["youtube_options"] = {"privacy_status": "public", "category_id": "24",
                                                 "language": "zh", "made_for_kids": False}
            else:
                parameters["video_url"] = item["r2_url"]
            entries.append({"account_group": "chinese", "account": route, "platform": route["platform"],
                            "publish_mode": "scheduled", "publish_at": publish_at,
                            "record": _candidate(item, route), "parameters": parameters, "assets": assets})
    prepared = prepare_publications(entries)
    result = execute_prepared_publications(prepared, print)
    if result["failed"]:
        raise RuntimeError(f"语言成片部分发布失败：{result['failed']}")
    return {"publish_at": publish_at, "run_id": run_id, **result}


async def schedule_publication(run_id: str, *, targets: list[str] | None = None) -> dict:
    """按自动任务的16点规则，使用与 MCP 相同的准备、执行和回执保存逻辑。"""
    return await asyncio.to_thread(_schedule_publication, run_id, targets)


async def check_accounts(publish_date: str, target_languages: list[str]) -> dict:
    """仅核验本次待发布平台对应的官方账号。"""
    from media_factory_mcp.publishing.services.account_routes import resolve_account_group

    plan = await asyncio.to_thread(get_publish_plan, publish_date, target_languages)
    targets = plan["publish_targets"] if plan["should_generate"] else plan["pending_targets"]
    if not targets:
        return {"status": "skipped", "reason": "没有待生产或待发布内容"}
    await asyncio.to_thread(resolve_account_group, "chinese", "language_learning", targets)
    print("**全部账号已登录，开始发布**", flush=True)
    return {"status": "ready", "platforms": targets}


async def produce_day(publish_date: str, target_languages: list[str]) -> dict:
    """领取词包并交付全部语言版本，失败时归还未使用词包。"""
    from tools.paths import PROJECT_ROOT
    from workflows.language_learning.workflow import run
    from workflows.language_learning.steps.packs import language_learning_check_production_output

    check = await asyncio.to_thread(language_learning_check_production_output, publish_date, target_languages=target_languages)
    if check["has_output"]:
        return {"status": "skipped", "reason": "所选语言已有成片"}
    work_dir = PROJECT_ROOT / "cache/github_actions/daily" / publish_date
    work_dir.mkdir(parents=True, exist_ok=True)
    return await run(publish_date, work_dir, target_languages, production_source="github_workflow")


async def publish_day(publish_date: str, target_languages: list[str]) -> dict:
    """检查成片完整性后预约尚未发布的平台。"""
    plan = await asyncio.to_thread(get_publish_plan, publish_date, target_languages)
    if not plan["pending_targets"]:
        return {"status": "skipped", "reason": "目标平台均已有发布记录"}
    run_id = plan["existing_run_id"] or f"run-{publish_date.replace('-', '')}"
    return await schedule_publication(run_id, targets=plan["pending_targets"])
