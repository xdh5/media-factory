"""语言学习自动化入口与发布调度。"""
import asyncio

from tools.database.production_records import list_production_outputs
from tools.database.publication_records import list_publication_records
from tools.publish_media.local_assets import current_language_outputs
from tools.publish_media import publish_local_outputs
from tools.production_dates import publish_date_from_run_id
from workflows.language_learning.config import (
    WORKFLOW_ID,
    learning_mode,
    normalize_publish_date,
    normalize_target_languages,
    video_content_kind,
)
from workflows.language_learning.schemas import VIDEO_FORMATS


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
        if int(row.get("content_part") or 1) == 1
    }
    pending_outputs = sorted(expected - existing)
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
    should_generate = bool(pending_outputs)
    return {
        "publish_date": normalized_date,
        "target_languages": selected,
        "should_generate": should_generate,
        "pending_outputs": pending_outputs,
        "should_resume_publish": not should_generate and bool(existing_run_id) and bool(pending_targets),
        "existing_run_id": existing_run_id,
        "pending_targets": pending_targets,
        "publish_targets": targets,
        "skip_reason": "" if should_generate else f"当天已有 {len(outputs)} 条成片记录、{len(publications)} 条发布记录",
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
    from tools.publish_media.accounts import resolve_account_group

    plan = await asyncio.to_thread(get_publish_plan, publish_date, target_languages)
    targets = plan["publish_targets"] if plan["should_generate"] else plan["pending_targets"]
    if not targets:
        return {"status": "skipped", "reason": "没有待生产或待发布内容"}
    await asyncio.to_thread(resolve_account_group, "chinese", "language_learning", targets)
    print("**全部账号已登录，开始发布**", flush=True)
    return {"status": "ready", "platforms": targets}


async def produce_day(publish_date: str, target_languages: list[str]) -> dict:
    """领取词包并交付全部语言版本，失败时归还未使用词包。"""
    import os
    from tools.paths import PROJECT_ROOT
    from workflows.language_learning.workflow import run
    from workflows.language_learning.steps.packs import language_learning_get_production_plan

    plan = await asyncio.to_thread(language_learning_get_production_plan, publish_date, target_languages=target_languages)
    if not plan["should_generate"]:
        return {"status": "skipped", "reason": plan["skip_reason"]}
    work_dir = PROJECT_ROOT / "cache/github_actions/daily" / publish_date
    work_dir.mkdir(parents=True, exist_ok=True)
    os.environ["DASHSCOPE_BUSINESS_LINE"] = "language_learning"
    return await run(publish_date, work_dir, plan, production_source="github_workflow")


async def publish_day(publish_date: str, target_languages: list[str]) -> dict:
    """检查成片完整性后预约尚未发布的平台。"""
    plan = await asyncio.to_thread(get_publish_plan, publish_date, target_languages)
    if plan["should_generate"]:
        raise RuntimeError(f"语言成片尚未补齐：{plan['pending_outputs']}")
    if not plan["pending_targets"]:
        return {"status": "skipped", "reason": "目标平台均已有发布记录"}
    run_id = plan["existing_run_id"] or f"run-{publish_date.replace('-', '')}"
    return await schedule_publication(run_id, targets=plan["pending_targets"])
