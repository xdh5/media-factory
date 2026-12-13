"""共用发布查重和参数组装，不设置业务默认值。"""

from pathlib import Path
import json
from tools.cloudflare.database.publication_records import list_publication_records, commit_publication_records
from .assets import download_assets, upload_public_video
from .finance_copy import finance_copy_assets, check_finance_copy


def publication_key(record: dict) -> tuple:
    """产物、平台、账号和分段共同确定一条发布记录。"""
    return (str(record["publication_id"]), str(record["platform"]),
            str(record["account_id"]), int(record.get("content_part") or 1))


def existing_publication_keys(business_line: str, run_id: str) -> set[tuple]:
    """查询一个生产批次中已经发布或预约的记录。"""
    return {publication_key(record) for record in list_publication_records(business_line=business_line, run_id=run_id)
            if record["status"] in {"published", "scheduled"}}


def check_publications(candidates: list[dict]) -> dict:
    """按调用方提供的标识检查重复，保留输入顺序和完整候选项。"""
    known = {}
    pending, existing, seen = [], [], set()
    for candidate in candidates:
        batch = candidate["business_line"], candidate["run_id"]
        ids = [candidate["publication_id"], *candidate.get("publication_id_aliases", [])]
        keys = {(batch, publication_key({**candidate, "publication_id": value})) for value in ids}
        if seen.intersection(keys):
            raise ValueError("本次清单包含相同内容、平台、账号和分段的重复项")
        seen.update(keys)
        if batch not in known:
            known[batch] = existing_publication_keys(*batch)
        duplicate = any(publication_key({**candidate, "publication_id": value}) in known[batch] for value in ids)
        (existing if duplicate else pending).append(candidate)
    return {"pending": pending, "existing": existing}


def _select_publications(entries: list[dict]) -> dict:
    """预览和准备共用输入检查及查重，不操作账号会话或素材。"""
    candidates = []
    for index, entry in enumerate(entries):
        if any(asset.get("parameter") in {"platform", "account_key", "client_ref", "publication_id"} for asset in entry.get("assets", [])):
            raise ValueError("素材不能覆盖平台、目标账号或回执标识")
        candidates.append({**entry["record"], "account_id": entry["account"]["platform_account_id"], "entry_index": index})
    from .publisher import resolve_platform, resolve_timings
    selection = check_publications(candidates)
    selection["timings"] = {}
    for row in selection["pending"]:
        index = row["entry_index"]
        entry = entries[index]
        spec = resolve_platform(entry["platform"])
        selection["timings"][index] = resolve_timings([spec], entry["publish_mode"], entry["publish_at"], None)[spec.code]
    return selection


def preview_publications(entries: list[dict]) -> dict:
    """显示账号、内容、时间和重复情况，不检查登录、不传输文件。"""
    from .publisher import resolve_platform
    selection = _select_publications(entries)
    pending = {candidate["entry_index"] for candidate in selection["pending"]}
    plan = []
    for index, entry in enumerate(entries):
        spec = resolve_platform(entry["platform"])
        timing = selection["timings"].get(index)
        plan.append({"account_group": entry["account_group"], "platform": spec.code,
                     "account_ref": entry["account"]["account_ref"], "account_id": entry["account"]["platform_account_id"],
                     "title": entry["record"]["title"], "parameters": entry["parameters"], "assets": entry.get("assets", []),
                     "publish_mode": timing["publish_mode"] if timing else entry["publish_mode"],
                     "publish_at": timing["publish_at"] if timing else entry["publish_at"],
                     "already_published": index not in pending,
                     "needs_public_url": index in pending and spec.connector == "official" and spec.code != "youtube" and not entry["parameters"].get("video_url")})
    return {"plan": plan, "pending_count": len(pending), "existing_count": len(selection["existing"])}


def prepare_publications(entries: list[dict]) -> dict:
    """统一查重、检查账号、下载或上传素材，返回可直接开始发布的完整准备结果。"""
    from .accounts import check_accounts
    from .publisher import prepare_requests, resolve_platform

    duplicates = _select_publications(entries)
    pending = [entries[row["entry_index"]] for row in duplicates["pending"]]
    if not pending:
        return {"publications": [], "records": [], "existing": duplicates["existing"], "assets": [], "uploads": []}
    accounts = {}
    for entry in pending:
        member = {**entry["account"], "platform": entry["platform"], "account_group": entry["account_group"],
                  "publish_targets": [entry["platform"]]}
        key = (member["account_group"], member["platform"], member["account_ref"],
               member.get("account_key"), member["platform_account_id"])
        accounts[key] = member
    check_accounts(list(accounts.values()))
    assets = download_assets([asset for entry in pending
                              for asset in [*entry.get("assets", []), *finance_copy_assets(entry)]])
    requests, records, uploads = [], [], {}
    for entry in pending:
        account = {**entry["account"], "platform": entry["platform"]}
        target = {**entry["parameters"], "platform": entry["platform"],
                  "account_key": account.get("account_key") or f"{entry['platform']}:{account['platform_account_id']}",
                  "client_ref": entry["record"]["publication_id"]}
        for asset in entry.get("assets", []):
            if asset.get("parameter"):
                path = Path(asset["destination_path"]).expanduser().resolve()
                mode = asset.get("read_as", "path")
                if mode == "path":
                    value = str(path)
                elif mode == "text":
                    value = path.read_text(encoding="utf-8").strip()
                elif mode == "json":
                    value = json.loads(path.read_text(encoding="utf-8"))[asset["json_field"]]
                else:
                    raise ValueError("read_as 只接受 path、text、json")
                target[asset["parameter"]] = value
        check_finance_copy(target, entry["record"], prepare=True)
        spec = resolve_platform(entry["platform"])
        if spec.connector == "official" and spec.code != "youtube" and not target.get("video_url"):
            source = str(Path(target["file"]).expanduser().resolve())
            if source not in uploads:
                uploads[source] = upload_public_video(source)
            target["video_url"] = uploads[source]["url"]
        requests.append({"account_group": entry["account_group"], "accounts": [account], "targets": [target],
                         "publish_mode": entry["publish_mode"], "publish_at": entry["publish_at"]})
        records.append({**entry["record"], "account_id": account["platform_account_id"], "connector": account["connector"]})
    # 文件落地后才能校验文章插图和本地媒体路径，规则复用 Publisher。
    prepare_requests(requests)
    return {"publications": requests, "records": records,
            "existing": duplicates["existing"], "assets": assets, "uploads": list(uploads.values()),
            "all_accounts_ready": True, "notice": "**全部账号已登录，开始发布**"}


def validate_prepared_publications(prepared: dict) -> None:
    """发布前核对准备结果中的内容、账号与回执基础字段，避免发出后才发现无法登记。"""
    requests, records = prepared["publications"], prepared["records"]
    if len(requests) != len(records):
        raise ValueError("准备结果中的发布清单与回执记录数量不一致")
    required = {"publication_id", "run_id", "business_line", "platform", "account_id", "connector", "content_part", "title"}
    for request, record in zip(requests, records, strict=True):
        missing = required - record.keys()
        if missing:
            raise ValueError("回执基础字段缺失：" + ", ".join(sorted(missing)))
        if len(request["targets"]) != 1 or len(request["accounts"]) != 1:
            raise ValueError("每份准备清单需要对应一个发布目标和账号")
        if (record["publication_id"] != request["targets"][0]["client_ref"]
                or str(record["account_id"]) != str(request["accounts"][0]["platform_account_id"])):
            raise ValueError("准备结果中的内容或账号不一致")
        check_finance_copy(request["targets"][0], record)


def save_publication_results(records: list[dict], requests: list[dict], results: list[dict]) -> dict:
    """后台任务和自动任务共用回执核验与登记。"""
    from publishing.platforms import resolve_platform
    if len(records) != len(requests):
        raise ValueError("准备记录数量与发布任务不一致")
    saved = []
    for entry in results:
        index = entry["request_index"]
        record, request = records[index], requests[index]
        targets = request["targets"]
        if len(targets) != 1:
            raise ValueError("每条准备记录需要对应一份单目标发布请求")
        target = targets[0]
        for sent in entry["result"]["published"]:
            if (record["publication_id"] != sent["client_ref"] or target["client_ref"] != sent["client_ref"]
                    or str(record["account_id"]) != str(sent["platform_account_id"])
                    or resolve_platform(target["platform"]).code != sent["platform"]):
                raise ValueError("平台回执与准备记录中的内容、账号或目标不一致")
            result = sent["result"]
            stored = {key: value for key, value in record.items() if key != "publication_id_aliases"}
            saved.append({**stored, "publish_mode": sent["publish_mode"], "publish_at": sent["publish_at"],
                          "status": "scheduled" if sent["publish_mode"] == "scheduled" else "published",
                          "external_id": result.get("video_id") or result.get("post_id") or result.get("id"),
                          "external_url": result.get("video_url") or result.get("platform_url") or result.get("url")})
    committed = []
    for offset in range(0, len(saved), 100):
        committed.extend(commit_publication_records(saved[offset:offset + 100])["records"])
    return {"records": committed}


def iter_prepared_publications(prepared: dict, progress=None, ready=None, receipt_received=None, request_progress=None):
    """统一执行查重、发送和回执保存；后台及自动任务只消费同一份执行结果。"""
    from .batches import execute_publications
    validate_prepared_publications(prepared)
    if not prepared["publications"]:
        return

    def pending(index):
        check_finance_copy(prepared["publications"][index]["targets"][0], prepared["records"][index])
        return bool(check_publications([prepared["records"][index]])["pending"])

    def save(index, result):
        # 后台先持久化平台原始回执，再尝试入库，保存失败时仍可核实实际发送情况。
        if receipt_received:
            receipt_received(index, result)
        saved = []
        if result["published"]:
            if request_progress:
                request_progress(index, "正在保存平台回执")
            elif progress:
                progress(f"第{index + 1}份清单已取得平台回执，正在保存记录")
            saved = save_publication_results(
                [prepared["records"][index]], [prepared["publications"][index]], [{"request_index": 0, "result": result}],
            )["records"]
        return saved

    yield from execute_publications(prepared["publications"], progress, ready, pending, save, request_progress)


def execute_prepared_publications(prepared: dict, progress=None) -> dict:
    """汇总自动任务的成功、跳过及失败结果。"""
    outcome = {"published": [], "failed": [], "skipped": list(prepared["existing"])}
    for index, result, saved in iter_prepared_publications(prepared, progress):
        if result.get("skipped"):
            outcome["skipped"].append(prepared["records"][index])
        outcome["published"].extend({"record": row, "result": sent["result"]}
                                    for row, sent in zip(saved, result["published"], strict=True))
        outcome["failed"].extend(result["failed"])
    return outcome
