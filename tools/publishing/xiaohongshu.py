"""通用成片的小红书发布清单、R2 恢复和已核实回执登记。"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from filelock import FileLock

from tools.cloudflare.database.production_records import list_production_outputs
from tools.cloudflare.database.publication_records import commit_publication_records, list_publication_records
from tools.production_outputs import complete_split_outputs
from tools.publishing.assets import download_assets
from tools.publishing.batch_jobs import process_is_running, start_background_process
from tools.publishing.xiaohongshu_bridge import open_publish_page, read_session_state
from tools.publishing.outputs import output_asset, select_outputs
from tools.publishing.production_dates import BEIJING_TIMEZONE, normalize_publish_date
from tools.publishing.publications import check_publications


CACHE = Path("cache/publishing/xiaohongshu")


def plan_directory(plan_id: str) -> Path:
    """每次准备独立保存清单与执行状态。"""
    return (CACHE / UUID(plan_id).hex).resolve()


def resolve_schedule(publish_at: str | None) -> str:
    """空值立即发布，明确预约转换为北京时间。"""
    if not publish_at or publish_at == "immediate":
        return ""
    scheduled = datetime.fromisoformat(publish_at)
    if scheduled.tzinfo is None:
        raise ValueError("预约时间须带时区")
    scheduled = scheduled.astimezone(BEIJING_TIMEZONE).replace(second=0, microsecond=0)
    if scheduled <= datetime.now(BEIJING_TIMEZONE):
        raise ValueError("指定预约时间必须晚于当前时间")
    return scheduled.isoformat(timespec="minutes")


def build_plan(publish_date: str, business_line: str, kinds: list[str], account_id: str | None,
               publish_at: str | None, split_kinds: list[str] | None,
               use_recommended_hashtags: bool = False) -> dict:
    """只读 D1 成片和发布历史，实际浏览器账号明确后按账号查重。"""
    publish_date = normalize_publish_date(publish_date)
    if not business_line.strip() or not kinds:
        raise ValueError("请指定业务和成片版本")
    rows = list_production_outputs(publish_date=publish_date, business_line=business_line)
    outputs = select_outputs(complete_split_outputs(rows, split_kinds or []), kinds)
    schedule_at = resolve_schedule(publish_at)
    candidates = [{
        "business_line": row["business_line"], "run_id": row["run_id"],
        "publication_id": row["production_id"],
        "publication_id_aliases": row["publication_id_aliases"],
        "platform": "xiaohongshu", "account_id": account_id,
        "content_part": int(row.get("content_part") or 1), "title": row["title"],
    } for row in outputs]
    if account_id:
        selection = check_publications(candidates)
    else:
        # 当前网页模式不读取账号，按平台、批次、来源别名和分片排除已发布内容。
        history = set()
        for run_id in {item["run_id"] for item in candidates}:
            records = list_publication_records(business_line=business_line, platform="xiaohongshu", run_id=run_id)
            history.update((run_id, item["publication_id"], int(item.get("content_part") or 1))
                           for item in records if item["status"] in {"published", "scheduled"})
        selection = {"pending": [], "existing": []}
        for item in candidates:
            exists = any((item["run_id"], alias, item["content_part"]) in history
                         for alias in item["publication_id_aliases"])
            selection["existing" if exists else "pending"].append(item)
    pending_keys = {(row["publication_id"], row["content_part"]) for row in selection["pending"]}
    pending = []
    for row, record in zip(outputs, candidates):
        if (record["publication_id"], record["content_part"]) not in pending_keys:
            continue
        directory = CACHE / "videos" / publish_date / row["business_line"] / row["run_id"] / row["content_kind"] / str(record["content_part"])
        video, assets = output_asset(row, directory)
        pending.append({"record": record, "version": row["content_kind"],
                        "video_path": str(video.resolve()), "assets": assets,
                        "title": row["title"],
                        **({} if use_recommended_hashtags else {"hashtags": row.get("hashtags") or ""}),
                        "schedule_at": schedule_at, "title_needs_edit": len(row["title"]) > 20})
    return {"publish_date": publish_date, "platform": "xiaohongshu", "account_id": account_id,
            "deduplication_complete": True, "deduplication_scope": "account" if account_id else "platform", "pending": pending,
            "existing": selection["existing"],
            "missing_versions": [kind for kind in kinds if not any(row["content_kind"] == kind for row in outputs)]}


def prepare_plan(plan: dict, titles: dict[str, str] | None) -> dict:
    """恢复待发成片并保存本地清单，不操作浏览器。"""
    if not plan["pending"] or plan["missing_versions"]:
        return {**plan, "status": "blocked" if plan["missing_versions"] else "skipped"}
    for item in plan["pending"]:
        record = item["record"]
        title = (titles or {}).get(record["publication_id"], item["title"]).strip()
        if not 1 <= len(title) <= 20:
            raise ValueError(f"请提供一至二十字的标题：{record['publication_id']}")
        item.update(title=title, title_needs_edit=False)
        record["title"] = title
    assets = download_assets([asset for item in plan["pending"] for asset in item["assets"]])
    plan_id = uuid4().hex
    directory = plan_directory(plan_id)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "publish-plan.json"
    publisher_manifest = directory / "publisher-manifest.json"
    publisher_jobs = [{
        "id": f"{item['record']['publication_id']}:part{item['record']['content_part']}",
        "video_path": item["video_path"], "title": item["title"],
        **({"hashtags": item["hashtags"]} if "hashtags" in item else {}),
        "schedule_at": datetime.fromisoformat(item["schedule_at"]).strftime("%Y-%m-%dT%H:%M") if item["schedule_at"] else "",
    } for item in plan["pending"]]
    publisher_manifest.write_text(json.dumps({"jobs": publisher_jobs}, ensure_ascii=False, indent=2), encoding="utf-8")
    result = {**plan, "plan_id": plan_id, "downloads": assets, "plan_path": str(path.resolve()),
              "publisher_manifest_path": str(publisher_manifest.resolve())}
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def sync_observed_results(plan_id: str) -> dict:
    """按本机清单和成功事件补记网页回执，不启动浏览器。"""
    directory = plan_directory(plan_id)
    plan = json.loads((directory / "publish-plan.json").read_text(encoding="utf-8"))
    state = read_session_state(directory / "session.json")
    items = {f"{item['record']['publication_id']}:part{item['record']['content_part']}": item
             for item in plan["pending"]}
    records = []
    for job in state["jobs"]:
        if job["status"] != "observed_success":
            continue
        item = items[job["id"]]
        event = job["events"][-1]
        scheduled = item["schedule_at"]
        expected = datetime.fromisoformat(scheduled).strftime("%Y-%m-%dT%H:%M") if scheduled else ""
        if event["status"] != "observed_success" or event["title"] != item["title"] or event["schedule_at"] != expected:
            raise ValueError("网页成功事件与任务清单不一致，请核实作品")
        record = item["record"]
        records.append({key: record[key] for key in ("publication_id", "run_id", "business_line", "content_part")})
        records[-1].update(platform="xiaohongshu", connector="userscript_observed", title=event["title"],
                           publish_mode="scheduled" if scheduled else "immediate",
                           status="scheduled" if scheduled else "published",
                           publish_at=scheduled or datetime.fromisoformat(event["at"]).astimezone(BEIJING_TIMEZONE).isoformat())
    return commit_publication_records(records) if records else {"records": []}


def record_verified_results(plan_id: str, results: list[dict]) -> dict:
    """仅登记宿主已在平台内容管理核实的结果，不执行发布。"""
    plan = json.loads((plan_directory(plan_id) / "publish-plan.json").read_text(encoding="utf-8"))
    pending = {(item["record"]["publication_id"], item["record"]["content_part"]): item
               for item in plan["pending"]}
    records, seen = [], set()
    for result in results:
        key = result["publication_id"], int(result["content_part"])
        item = pending[key]
        if key in seen:
            raise ValueError("核实结果包含重复的成片记录")
        seen.add(key)
        if not str(result.get("account_id") or "").strip() or (plan["account_id"] and result["account_id"] != plan["account_id"]):
            raise ValueError("核实结果与准备时的小红书账号不一致")
        status = result["status"]
        if status not in {"published", "scheduled"}:
            raise ValueError("只能登记已发布或已预约的笔记")
        if not result.get("external_id") and not result.get("external_url"):
            raise ValueError("核实结果必须包含平台作品 ID 或作品链接")
        title = str(result["title"]).strip()
        if not title or len(title) > 20:
            raise ValueError("核实结果须填写实际发布的标题，且不超过二十个字符")
        publish_at = datetime.fromisoformat(result["publish_at"])
        if publish_at.tzinfo is None:
            raise ValueError("核实结果的发布时间须带时区")
        record = {key: value for key, value in item["record"].items() if key != "publication_id_aliases"}
        records.append({**record, "account_id": result["account_id"], "connector": "userscript", "title": title,
                        "publish_mode": "scheduled" if status == "scheduled" else "immediate",
                        "status": status, "publish_at": publish_at.isoformat(),
                        "external_id": result.get("external_id"), "external_url": result.get("external_url")})
    committed = []
    for offset in range(0, len(records), 100):
        committed.extend(commit_publication_records(records[offset:offset + 100])["records"])
    return {"records": committed}


def start_session(plan_id: str) -> dict:
    """同一清单仅启动一次，油猴领取后直接执行。"""
    directory = plan_directory(plan_id)
    manifest = directory / "publisher-manifest.json"
    state = directory / "session.json"
    if not manifest.is_file():
        raise ValueError("找不到准备好的小红书发布清单")
    with FileLock(str(directory / "start.lock")):
        if state.exists():
            raise ValueError("该清单已启动，请查询状态并核实平台结果")
        # Windows 后台服务可能没有交互桌面，由当前 MCP 进程在服务就绪后请求系统打开网页。
        command = [sys.executable, "-X", "utf8", "-m", "tools.publishing.xiaohongshu_bridge",
                   "serve", "--manifest", str(manifest), "--state", str(state), "--no-open", "--plan-id", plan_id]
        pid = start_background_process(command, state, dict(os.environ))
        for _ in range(100):
            if state.exists():
                result = {"plan_id": plan_id, "state_path": str(state)}
                session = json.loads(state.read_text(encoding="utf-8"))
                if session.get("claimed_at") or session.get("closed_at"):
                    return {**result, "notice": "会话已领取或结束，请跟进执行状态。"}
                return {**result, **open_publish_page()}
            if not process_is_running(pid):
                raise RuntimeError("本机任务服务启动失败，请检查本机端口 43871 是否被占用、视频文件与清单是否有效")
            time.sleep(0.1)
        raise TimeoutError("本机任务服务尚未返回状态，请先查询会话再处理")


def session_status(plan_id: str, *, stop: bool = False) -> dict:
    """通过 Factory 查询或关闭本机会话，保留执行记录。"""
    state = plan_directory(plan_id) / "session.json"
    if not state.is_file():
        raise ValueError("未找到本机会话状态")
    return read_session_state(state, stop=stop)
