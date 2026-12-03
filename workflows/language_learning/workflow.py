"""从已验收词包制作语言学习成片并交付 R2。"""
import asyncio
import json
from pathlib import Path
from urllib.parse import unquote, urlparse

from .steps.packs import language_learning_claim_pack
from .steps.packs import language_learning_get_production_config
from .steps.packs import language_learning_get_production_plan
from .steps.cards import compose_fixed_cards_from_subjects
from .steps.videos import create_vocabulary_videos
from .steps.delivery import PUBLISH_MANIFEST_FILENAME, attach_publish_manifest, upload_publish_assets_to_r2
from .infrastructure.packs import release_language_learning_pack
from .config import production_dirs, production_run_id, normalize_publish_date
from tools.r2_files import download_file
from .config import learning_mode
from .schemas import ProductionPlan, ProductionResult
from .parameters import DEFAULT_TARGET_LANGUAGES


async def _run_blocking_step(function, *arguments, **keywords):
    """取消时等待当前线程步骤结束，再由工作流归还词包。"""
    task = asyncio.create_task(asyncio.to_thread(function, *arguments, **keywords))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


async def run(publish_date: str, work_dir: Path, plan: ProductionPlan, *, production_source: str = "local_mcp") -> ProductionResult:
    """按生产计划制作语言学习成片并交付 R2。

    Args:
        publish_date: 本次生产对应的北京时间计划日期，格式为 YYYY-MM-DD。
        work_dir: 本次任务的工作目录，用于保存下载的主体图和中间产物。
        plan: 生产计划，包含目标语言、待生成版本和已完成成片记录。
        production_source: 生产来源标识，用于记录本次成片来自本地 MCP 还是 GitHub 工作流。

    Returns:
        包含生产批次、发布清单、R2 地址和成片记录的结果。
    """
    publish_date = normalize_publish_date(publish_date)
    run_id = production_run_id(publish_date)
    try:
        claimed = await _run_blocking_step(language_learning_claim_pack, publish_date, plan["target_languages"])
        pack, run_id = claimed["pack"], claimed["run_id"]
        topic = pack["topic"]
        words = {learning_mode(language): rows for language, rows in pack["words"]["languages"].items()}
        modes = list(dict.fromkeys(item["learning_mode"] for item in plan["pending_outputs"]))
        config = await _run_blocking_step(language_learning_get_production_config, topic, plan["target_languages"])
        # 补片时保留同一批次已经交付的版本，合成服务会合并发布清单。
        items = {}
        for row in plan["completed_outputs"]:
            if row["run_id"] != run_id:
                continue
            kind = str(row["content_kind"])
            mode = kind.removesuffix("-quiz")
            item = items.setdefault(kind, {"learning_mode": mode,
                "video_format": "quiz" if kind.endswith("-quiz") else "standard",
                "title": row["title"], "tags": str(row.get("hashtags") or "").split(),
                "short_title": config["publish_config"].get(mode, {}).get("short_title", ""), "videos": []})
            item["videos"].append({"content_part": int(row.get("content_part") or 1),
                "title": row["title"], "output_path": "", "video_url": row["r2_url"],
                "r2_key": unquote(urlparse(row["r2_url"]).path).lstrip("/")})
        if items:
            (Path(claimed["output_dir"]) / PUBLISH_MANIFEST_FILENAME).write_text(
                json.dumps({"items": list(items.values())}, ensure_ascii=False, indent=2), encoding="utf-8")
        word_count = len(words[modes[0]])
        if len(pack["image_urls"]) != word_count:
            raise ValueError(f"词包包含 {word_count} 个单词，但提供了 {len(pack['image_urls'])} 张主体图")
        subject_paths = []
        for index, url in enumerate(pack["image_urls"], 1):
            path = work_dir / "pack-subjects" / run_id / f"{index:02d}.png"
            await _run_blocking_step(download_file, unquote(urlparse(url).path).lstrip("/"), path)
            subject_paths.append(str(path))
        card_dirs = {}
        for mode in modes:
            cards = await _run_blocking_step(compose_fixed_cards_from_subjects, subject_paths, words[mode],
                mode, pack["words"]["_topic_english"], production_dirs(run_id)[0] / "cards" / mode)
            card_dirs[mode] = cards["output_dir"]
        rendered = await _run_blocking_step(create_vocabulary_videos, card_dirs, {mode: words[mode] for mode in modes},
            run_id, topic, production_source,
            voices=config["voices"], pending_outputs=plan["pending_outputs"],
            hashtags_by_mode={mode: item["tags"] for mode, item in config["publish_config"].items()})
        manifest = attach_publish_manifest(rendered, {mode: words[mode] for mode in modes}, config["publish_config"])
        remote = await _run_blocking_step(upload_publish_assets_to_r2, manifest["manifest_path"])
        return {"run_id": run_id, "manifest": manifest, "r2": {"manifest": {"url": remote["manifest_url"]}},
                "production_outputs": remote.get("production_outputs") or [], "topic": topic}
    except BaseException:
        await _run_blocking_step(release_language_learning_pack, run_id=run_id, publish_date=publish_date)
        raise


def start_production(publish_date: str, target_languages: list[str] | None = None) -> dict:
    """提交所选目标语言的后台生产任务。

    Args:
        publish_date: 计划生产日期，使用北京时间，格式为 YYYY-MM-DD。
        target_languages: 本次目标语言列表；省略时使用 parameters.py 中的默认值。

    Returns:
        后台任务路径；如果所选语言已经完成，则返回跳过原因。
    """
    from tools.task_runner import submit_task as runner_submit_task
    target_languages = target_languages or list(DEFAULT_TARGET_LANGUAGES)
    plan = language_learning_get_production_plan(publish_date, target_languages=target_languages)
    if not plan['should_generate']:
        return {'skipped': True, 'reason': plan['skip_reason']}
    run_id = production_run_id(publish_date)
    cache_root, _ = production_dirs(run_id)
    return {**runner_submit_task(cache_dir=cache_root, run_id=run_id, step="production:" + ",".join(plan["target_languages"]), fn=lambda: asyncio.run(run(publish_date, cache_root, plan))), 'poll_tool': 'language_learning_poll_task'}
