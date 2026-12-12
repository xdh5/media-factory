"""韩语成片的小红书发布清单、R2 恢复和已核实回执登记。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from tools.cloudflare.database.production_records import list_production_outputs
from tools.cloudflare.database.publication_records import commit_publication_records
from tools.publishing.assets import download_assets
from tools.publishing._constants import media_publisher_root
from tools.publishing.outputs import output_asset, select_outputs
from tools.publishing.production_dates import BEIJING_TIMEZONE, normalize_publish_date
from tools.publishing.publications import check_publications
from workflows.language_learning.steps.files import WORKFLOW_ID, current_language_outputs


def resolve_schedule(publish_date: str, publish_at: str | None) -> str:
    """默认日期当天十六点，已过则立即发布；明确预约必须是未来时间。"""
    if publish_at == "immediate":
        return ""
    value = publish_at or f"{publish_date}T16:00:00+08:00"
    scheduled = datetime.fromisoformat(value)
    if scheduled.tzinfo is None:
        scheduled = scheduled.replace(tzinfo=BEIJING_TIMEZONE)
    scheduled = scheduled.astimezone(BEIJING_TIMEZONE)
    if scheduled <= datetime.now(BEIJING_TIMEZONE):
        if publish_at:
            raise ValueError("指定预约时间必须晚于当前时间")
        return ""
    return scheduled.isoformat(timespec="minutes")


def build_plan(publish_date: str, versions: list[str], account_id: str | None,
               publish_at: str | None) -> dict:
    """只读 D1 成片和发布历史；实际浏览器账号明确后按账号查重。"""
    publish_date = normalize_publish_date(publish_date)
    kinds = ["en-ko" if version == "standard" else "en-ko-quiz" for version in versions]
    rows = current_language_outputs(list_production_outputs(
        publish_date=publish_date, business_line=WORKFLOW_ID))
    outputs = select_outputs(rows, kinds)
    schedule_at = resolve_schedule(publish_date, publish_at)
    candidates = [{
        "business_line": WORKFLOW_ID, "run_id": row["run_id"],
        "publication_id": row["production_id"],
        "publication_id_aliases": row["publication_id_aliases"],
        "platform": "xiaohongshu", "account_id": account_id,
        "content_part": int(row.get("content_part") or 1), "title": row["title"],
    } for row in outputs]
    selection = check_publications(candidates) if account_id else {"pending": candidates, "existing": []}
    pending_keys = {(row["publication_id"], row["content_part"]) for row in selection["pending"]}
    pending = []
    for row, record in zip(outputs, candidates):
        if (record["publication_id"], record["content_part"]) not in pending_keys:
            continue
        directory = Path("cache/publishing/xiaohongshu") / publish_date / row["run_id"] / row["content_kind"] / str(record["content_part"])
        video, assets = output_asset(row, directory)
        pending.append({"record": record, "version": row["content_kind"],
                        "video_path": str(video.resolve()), "assets": assets,
                        "title": row["title"], "hashtags": row.get("hashtags") or "",
                        "schedule_at": schedule_at, "title_needs_edit": len(row["title"]) > 20})
    return {"publish_date": publish_date, "platform": "xiaohongshu", "account_id": account_id,
            "deduplication_complete": bool(account_id), "pending": pending,
            "existing": selection["existing"],
            "missing_versions": [kind for kind in kinds if not any(row["content_kind"] == kind for row in outputs)]}


def prepare_plan(plan: dict) -> dict:
    """宿主完成本次全部账号预检后，恢复待发成片并保存本地清单。"""
    if not plan["deduplication_complete"]:
        raise ValueError("下载前必须提供真实浏览器账号 ID 并完成查重")
    assets = download_assets([asset for item in plan["pending"] for asset in item["assets"]])
    directory = Path("cache/publishing/xiaohongshu") / plan["publish_date"]
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "publish-plan.json"
    publisher_manifest = directory / "publisher-manifest.json"
    publisher_jobs = [{
        "id": f"{item['record']['publication_id']}:part{item['record']['content_part']}",
        "video_path": item["video_path"], "title": item["title"],
        "hashtags": item["hashtags"], "ai_generated": True,
        "schedule_at": datetime.fromisoformat(item["schedule_at"]).strftime("%Y-%m-%dT%H:%M") if item["schedule_at"] else "",
    } for item in plan["pending"]]
    publisher_manifest.write_text(json.dumps({"jobs": publisher_jobs}, ensure_ascii=False, indent=2), encoding="utf-8")
    result = {**plan, "downloads": assets, "plan_path": str(path.resolve()),
              "publisher_manifest_path": str(publisher_manifest.resolve())}
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def record_verified_results(plan_path: str, results_path: str) -> dict:
    """仅登记宿主已在平台内容管理核实的结果，不执行发布。"""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    results = json.loads(Path(results_path).read_text(encoding="utf-8"))
    pending = {(item["record"]["publication_id"], item["record"]["content_part"]): item
               for item in plan["pending"]}
    records, seen = [], set()
    for result in results:
        key = result["publication_id"], int(result["content_part"])
        item = pending[key]
        if key in seen:
            raise ValueError("核实结果包含重复的成片记录")
        seen.add(key)
        if result["account_id"] != plan["account_id"]:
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
        records.append({**record, "connector": "userscript", "title": title,
                        "publish_mode": "scheduled" if status == "scheduled" else "immediate",
                        "status": status, "publish_at": publish_at.isoformat(),
                        "external_id": result.get("external_id"), "external_url": result.get("external_url")})
    committed = []
    for offset in range(0, len(records), 100):
        committed.extend(commit_publication_records(records[offset:offset + 100])["records"])
    return {"records": committed}


def main() -> None:
    """预览、恢复素材、连接 Publisher 油猴或登记平台核实结果。"""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preview", "prepare"):
        command = commands.add_parser(name, help="只读预览" if name == "preview" else "账号预检后恢复素材")
        command.add_argument("--publish-date", required=True, help="成片计划日期")
        command.add_argument("--versions", nargs="+", choices=("standard", "quiz"), default=["standard", "quiz"], help="原版或问答版")
        command.add_argument("--account-id", required=name == "prepare", help="真实浏览器账号 ID，不是账号组")
        command.add_argument("--publish-at", help="带时区预约时间，或 immediate 表示立即发布")
    record = commands.add_parser("record", help="登记已在平台核实的结果")
    record.add_argument("--plan", required=True, help="准备阶段保存的发布清单")
    record.add_argument("--results", required=True, help="平台核实结果 JSON 数组")
    serve = commands.add_parser("serve", help="通过 Publisher 本机任务服务交给油猴执行")
    serve.add_argument("--plan", required=True, help="准备阶段保存的发布清单")
    serve.add_argument("--state", help="本次油猴执行状态文件，默认自动生成")
    args = parser.parse_args()
    if args.command == "serve":
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        command = [sys.executable, str(media_publisher_root() / "userscripts/xiaohongshu_bridge.py"),
                   "serve", "--manifest", plan["publisher_manifest_path"]]
        if args.state:
            command.extend(["--state", args.state])
        subprocess.run(command, check=True)
        return
    if args.command == "record":
        result = record_verified_results(args.plan, args.results)
    else:
        plan = build_plan(args.publish_date, args.versions, args.account_id, args.publish_at)
        result = prepare_plan(plan) if args.command == "prepare" else plan
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
