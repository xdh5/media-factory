"""校验明确的发布清单，执行时直接复用 Publisher。"""

from .accounts import accounts_for_targets, check_accounts
from publishing.batch import expand_request, _check_target, publish_batch
from publishing.platforms import resolve_platform
from publishing.schedule import resolve_timings


def prepare_requests(publications: list[dict], *, verify: bool = False, progress=None) -> list[dict]:
    """共用请求展开、排期校验和账号选择。"""
    if not publications:
        raise ValueError("至少提供一份发布清单")
    plans = []
    all_accounts = {}
    allowed = {"account_group","targets","platforms","items","publish_mode","publish_at","publish_at_by_platform","accounts"}
    for request in publications:
        unknown = set(request) - allowed
        if unknown:
            raise ValueError("发布清单不支持这些字段：" + ", ".join(sorted(unknown)))
        group = str(request.get("account_group") or "").strip().casefold()
        if not group:
            raise ValueError("每份发布清单须填写 account_group")
        request = {**request, "account_group": group}
        targets = expand_request(request)
        specs = []
        for target in targets:
            spec = resolve_platform(target["platform"])
            _check_target(target, spec)
            if spec not in specs:
                specs.append(spec)
        timings = resolve_timings(specs, request.get("publish_mode"), request.get("publish_at"), request.get("publish_at_by_platform"))
        accounts = request.get("accounts")
        if accounts is not None:
            if not isinstance(accounts, list) or not accounts:
                raise ValueError("accounts 必须是非空账号列表")
            accounts = [{**row, "account_group": group, "publish_targets": [row["platform"]]} for row in accounts]
            selected = []
            for target in targets:
                matches = [row for row in accounts if row["platform"] == target["platform"] and
                           (not target.get("account_key") or target["account_key"] ==
                            (row.get("account_key") or f"{row['platform']}:{row['platform_account_id']}"))]
                if not matches:
                    raise ValueError(f"accounts 缺少目标账号：{target['platform']} / {target.get('account_key')}")
                selected.extend(matches)
            accounts = selected
        else:
            accounts = accounts_for_targets(group, targets)
        keys = []
        for account in accounts:
            key = (group,account["platform"],account["account_ref"],account.get("account_key"),account.get("platform_account_id"))
            if key not in keys:
                keys.append(key)
            all_accounts[key] = account
        plans.append({"request":request,"targets":targets,"timings":timings,"account_keys":keys})
    if verify:
        checked = check_accounts(list(all_accounts.values()), progress)
        all_accounts = {(row["account_group"],row["platform"],row["account_ref"],row.get("account_key"),row.get("platform_account_id")):row for row in checked}
    for plan in plans:
        plan["accounts"] = [all_accounts[key] for key in plan.pop("account_keys")]
    return plans


def publish_request(plan: dict, progress=None) -> dict:
    """只执行显式内容和排期，不查业务库、不补写文案。"""
    request = plan["request"]
    raw_targets = request.get("targets")
    if raw_targets is None:
        platforms = list(dict.fromkeys(resolve_platform(name).code for name in request["platforms"]))
        raw_targets = [{**item, "platform": platform} for item in request["items"] for platform in platforms]
    routes, targets = {}, []
    for raw, target in zip(raw_targets, plan["targets"], strict=True):
        for account in plan["accounts"]:
            platform = account["platform"]
            account_key = account.get("account_key") or f"{platform}:{account['platform_account_id']}"
            if platform != target["platform"] or (target["account_key"] and target["account_key"] != account_key):
                continue
            # 同一头条账号可同时发视频、文章和微头条，路由键包含发布目标。
            route_key = f"{platform}:{account_key}"
            routes[route_key] = {**account, "account_group": account["account_ref"], "runtime_platform": platform}
            targets.append({**raw, "account_key": route_key})
    execution = {key: value for key, value in request.items() if key not in {"targets", "platforms", "items", "accounts"}}
    return publish_batch({**execution, "targets": targets}, progress, account_routes=routes)
