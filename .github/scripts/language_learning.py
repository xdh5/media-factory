"""语言学习自动化入口与发布调度。"""
import asyncio

from media_factory_mcp.infrastructure.database.production_records import list_production_outputs
from media_factory_mcp.infrastructure.database.publication_records import list_publication_records
from media_factory_mcp.infrastructure.publish_media.local_assets import current_language_outputs
from media_factory_mcp.infrastructure.publish_media import publish_local_outputs
from media_factory_mcp.infrastructure.production_dates import publish_date_from_run_id
from workflows.language_learning.steps.files import WORKFLOW_ID, video_content_kind
from workflows.language_learning.infrastructure.languages import learning_mode, normalize_target_languages
from media_factory_mcp.infrastructure.production_dates import normalize_publish_date
from workflows.language_learning.parameters import VIDEO_FORMATS


def get_publish_plan(publish_date: str, target_languages: list[str]) -> dict:
    """为 GitHub 发布 Action 查询成片完整度与尚未发布的平台。"""
    normalized_date = normalize_publish_date(publish_date)
    selected = normalize_target_languages(target_languages)
    modes = [learning_mode(language) for language in selected]
    outputs = current_language_outputs(list_production_outputs(
        publish_date=normalized_date,
        business_line=WORKFLOW_ID,
    ))
    publications = list_publication_records(business_line=WORKFLOW_ID, publish_date=normalized_date)
    github_outputs = [row for row in outputs if row.get("source") == "github_workflow" and row.get("r2_url")]
    existing_run_id = str(github_outputs[0].get("run_id") or "") if github_outputs else ""
    expected = {
        video_content_kind(mode, video_format)
        for mode in modes
        for video_format in VIDEO_FORMATS
    }
    existing = {
        str(row["content_kind"])
        for row in outputs
        if row.get("r2_url")
    }
    has_output = bool(expected & existing)
    published = {
        (str(row["publication_id"]).split(":")[-2], str(row["platform"]).casefold(), int(row.get("content_part") or 1))
        for row in publications
        if ":" in str(row.get("publication_id") or "")
    }
    publishable = [
        row for row in (github_outputs or outputs)
        if "en-zh" in modes and row.get("content_kind") in {"en-zh", "en-zh-quiz"}
    ]
    targets = ["youtube", "tiktok", "instagram", "facebook"]
    pending_targets = [
        target for target in targets
        if any((row["content_kind"], target, int(row.get("content_part") or 1)) not in published for row in publishable)
    ]
    should_generate = not has_output
    return {
        "publish_date": normalized_date,
        "target_languages": selected,
        "should_generate": should_generate,
        "should_resume_publish": not should_generate and bool(existing_run_id) and bool(pending_targets),
        "existing_run_id": existing_run_id,
        "pending_targets": pending_targets,
        "publish_targets": targets,
        "skip_reason": "所选语言尚无成片" if should_generate else "所选语言已有成片",
    }


async def schedule_publication(
    run_id: str,
    *,
    targets: list[str] | None = None,
) -> dict:
    """调用发布工具，把 GitHub/R2 成片通过官方接口排到北京时间 16:00。"""
    publish_date = publish_date_from_run_id(run_id)
    publish_at = f"{publish_date}T16:00:00+08:00"
    supported_targets = ["youtube", "tiktok", "instagram", "facebook"]
    selected_targets = [
        str(item).strip().casefold()
        for item in (supported_targets if targets is None else targets)
        if str(item).strip()
    ]
    unknown = set(selected_targets) - set(supported_targets)
    if unknown:
        raise RuntimeError(f"不支持的语言学习发布平台：{', '.join(sorted(unknown))}")
    if not selected_targets:
        return {"success": True, "skipped": True, "reason": "该计划发布日期四个平台都已有发布记录"}
    result = await asyncio.to_thread(
        publish_local_outputs,
        business_line="language_learning",
        publish_date=publish_date,
        account_group="chinese",
        platforms=selected_targets,
        content_kind="en-zh",
        publish_mode="scheduled",
        publish_at=publish_at,
    )
    completed_channels = {
        str(item.get("record", {}).get("platform") or "").strip().casefold()
        for item in result.get("published") or []
    }
    completed_channels.update(
        str(item.get("platform") or "").strip().casefold()
        for item in result.get("skipped") or []
    )
    missing_channels = set(selected_targets) - completed_channels
    if missing_channels:
        raise RuntimeError(f"四平台排期返回不完整，缺少：{', '.join(sorted(missing_channels))}")
    return {"publish_at": publish_at, "run_id": run_id, **result}


async def check_accounts(publish_date: str, target_languages: list[str]) -> dict:
    """仅核验本次待发布平台对应的官方账号。"""
    from media_factory_mcp.infrastructure.publish_media.accounts import resolve_account_group

    plan = await asyncio.to_thread(get_publish_plan, publish_date, target_languages)
    targets = plan["publish_targets"] if plan["should_generate"] else plan["pending_targets"]
    if not targets:
        return {"status": "skipped", "reason": "没有待生产或待发布内容"}
    await asyncio.to_thread(resolve_account_group, "chinese", "language_learning", targets)
    print("**全部账号已登录，开始发布**", flush=True)
    return {"status": "ready", "platforms": targets}


async def produce_day(publish_date: str, target_languages: list[str]) -> dict:
    """领取词包并交付全部语言版本，失败时归还未使用词包。"""
    from media_factory_mcp.infrastructure.paths import PROJECT_ROOT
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
