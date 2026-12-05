"""读取 Publisher 账号配置并检查本次全部目标账号。"""

from __future__ import annotations
from contextlib import nullcontext
from importlib import import_module
import os
from ._constants import media_publisher_root
from ._errors import PublishAccountGroupError
from .browser_accounts import list_publisher_accounts, list_publisher_login_states, probe_browser_accounts
from .publisher_cli import query_publisher_accounts

os.environ.setdefault("MEDIA_PUBLISHER_DIR", str(media_publisher_root()))
from publishing.platforms import resolve_platform

def _official_account_rows(group: str) -> list:
    """读取本次真实授权结果，不复用上次预检。"""
    payload = query_publisher_accounts(group, official=True)
    return payload if isinstance(payload, list) else payload.get("accounts", [])

def _official_members(member: dict) -> list[dict]:
    if member.get("account_key"):
        from platform_api.account_registry import verify_account
        route = {**member, "account_id": member["connector_account_id"], "account_group": member["account_ref"]}
        try:
            return [{**route, **verify_account(member)}]
        except Exception as exc:
            return [{**route, "login_status": "error", "error": str(exc)}]
    platform = str(member["platform"])
    account_ref = str(member.get("account_ref") or "").strip()
    display_name = str(member.get("display_name") or account_ref)
    stored_platform_account_id = str(member.get("platform_account_id") or "").strip()
    return [
        {**member, "display_name": row.get("display_name") or display_name, "login_status": "connected",
         "account_id": str(row.get("account_id") or ""), "platform_account_id": stored_platform_account_id}
        for row in _official_account_rows(account_ref)
        if str(row.get("platform") or "") == platform
        and str(row.get("platform_account_id") or "") == stored_platform_account_id
    ]


def _check_official_readiness(member: dict, route: dict) -> None:
    """复用 Publisher 的授权和账号健康检查，不上传文件。"""
    from platform_api.account_registry import account_context

    context = account_context(member) if member.get("account_key") else nullcontext(member["account_ref"])
    with context as account_key:
        if member["platform"] != "youtube":
            api = import_module(f"platform_api.{member['platform']}.publish_to_{member['platform']}")
            api._client.check_account_health(route["account_id"])
        elif not member.get("account_key"):
            from google_auth_httplib2 import AuthorizedHttp
            from googleapiclient.discovery import build
            from platform_api.youtube.publish_to_youtube import YouTubeHttp, _load_credentials

            transport = YouTubeHttp()
            try:
                client = build("youtube", "v3", http=AuthorizedHttp(_load_credentials(route["account_id"], account_key), http=transport), cache_discovery=False)
                channels = client.channels().list(part="id", mine=True).execute().get("items", [])
                if str(member["platform_account_id"]) not in {str(row["id"]) for row in channels}:
                    raise PublishAccountGroupError("YouTube 授权账号与本次目标不一致")
            finally:
                transport.close()



def check_accounts(members: list[dict], progress=None) -> list[dict]:
    """全部账号检查完后再判断，任一失败就拒绝整批发布。"""
    account_group = ", ".join(sorted({member.get("account_group") or member["account_ref"] for member in members}))
    checks, routes = [], []
    browser_results = {}
    for member in members:
        platform, account_ref = member["platform"], member["account_ref"]
        if resolve_platform(platform).connector == "browser":
            member = {**member, "connector": "media-publisher"}
        probe_platform = "toutiao" if resolve_platform(platform).partition_name == "头条" else platform
        targets = member.get("publish_targets") or [platform]
        member_routes = []
        for target in targets:
            state = {"platform": platform, "account_ref": account_ref, "account_key": member.get("account_key"),
                     "platform_account_id": member.get("platform_account_id"), "publish_target": target,
                     "status": "error", "login_required": False}
            if progress:
                progress(f"正在预检 {account_ref} / {target}")
            try:
                if member.get("error"):
                    raise PublishAccountGroupError(member["error"])
                if not member.get("platform_account_id"):
                    raise PublishAccountGroupError("账号缺少平台账号ID")
                if member["connector"] == "media-publisher":
                    key = (account_ref, target)
                    if key not in browser_results:
                        browser_results[key] = probe_browser_accounts([account_ref], publish_target=target)
                    detected = browser_results[key]
                    matching_states = [row for row in list_publisher_login_states(rows=detected)
                                       if row["platform"] == probe_platform and row["account_ref"] == account_ref]
                    if len(matching_states) == 1:
                        state.update({key: matching_states[0][key] for key in ("status", "login_required", "reason", "screenshot_path", "current_url")})
                    matches = [row for row in list_publisher_accounts(rows=detected)
                               if row["platform"] == probe_platform and row["account_ref"] == account_ref]
                    if len(matches) != 1:
                        raise PublishAccountGroupError(state.get("reason") or "目标账号未通过真实发布页检查")
                    actual_id = matches[0]["raw"].get("platformAccountId")
                    if actual_id and member.get("identity_required", True) and str(actual_id) != str(member["platform_account_id"]):
                        raise PublishAccountGroupError("实际登录账号与配置的平台账号ID不一致")
                    route = {**member, **matches[0], "platform_account_id": member["platform_account_id"], "platform": platform}
                else:
                    verified = _official_members(member)
                    if len(verified) != 1 or verified[0].get("login_status") != "connected":
                        raise PublishAccountGroupError("；".join(str(row.get("error") or "授权未通过") for row in verified) or "未找到目标账号的有效授权")
                    route = verified[0]
                    _check_official_readiness(member, route)
                route = {**route, "account_ref": account_ref, "account_group": member.get("account_group") or account_ref,
                         "account_key": member.get("account_key")}
                state.update(status="connected", reason="真实发布页或官方授权已通过")
                member_routes.append(route)
            except Exception as error:
                state["reason"] = str(error)
                if not state["login_required"]:
                    state["status"] = "error"
            checks.append(state)
        if len(member_routes) == len(targets):
            routes.append(member_routes[0])
    failed = [state for state in checks if state["status"] != "connected"]
    if failed:
        raise PublishAccountGroupError(
            "本次账号未全部通过，未恢复、上传或发布素材：" + "；".join(
                f"{row['account_ref']}/{row['publish_target']}：{row['reason']}" for row in failed),
            {"all_accounts_ready": False, "account_group": account_group, "account_states": checks,
             "failed_accounts": failed, "login_required": [{**row, "account_group": row["account_ref"], "login_tool": "login"}
                                                          for row in failed if row["login_required"]],
             "inspection_errors": [row for row in failed if not row["login_required"]],
             "login_tool": "login"},
        )
    return routes


def list_account_groups(account_group: str | None = None, platforms: list[str] | None = None) -> dict:
    """只读取 Publisher 的账号目录和本地会话配置。"""
    from platform_api.account_registry import registry
    from publishing.accounts import list_data_groups, require_group, _browser_accounts
    data = registry()
    names = [require_group(account_group)] if account_group else list_data_groups()
    wanted = {resolve_platform(value).code for value in platforms} if platforms else None
    groups = []
    for name in names:
        codes = {group["code"] for group in data["groups"] if group["name"] == name and group.get("enabled", True)}
        members = []
        for row in data["members"]:
            if row["group_code"] not in codes or not row.get("enabled", True):
                continue
            spec = resolve_platform(row["platform"])
            targets = ["toutiao", "toutiao_article", "toutiao_micro"] if spec.code == "toutiao" else [spec.code]
            for target in targets:
                if wanted is None or target in wanted:
                    members.append({**row, "platform": target, "account_group": name,
                                    "account_ref": row.get("account_ref") or name,
                                    "account_id": row.get("connector_account_id") or row.get("account_ref") or name,
                                    "platform_account_id": row.get("platform_account_id") or row.get("account_ref") or name,
                                    "identity_required": bool(row.get("platform_account_id")),
                                    "connector": "media-publisher" if spec.connector == "browser" else "official"})
        if not codes:
            members.extend({**row, "connector":"media-publisher", "identity_required": False} for row in _browser_accounts(name)
                           if wanted is None or row["platform"] in wanted)
        groups.append({"name":name,"members":members})
    return {"groups":groups}


def accounts_for_targets(account_group: str, targets: list[dict]) -> list[dict]:
    """按明确的平台和账号标识选择目标，不代替其他账号。"""
    members = list_account_groups(account_group, [target["platform"] for target in targets])["groups"][0]["members"]
    selected = {}
    for target in targets:
        matches = [member for member in members if member["platform"] == target["platform"]
                   and (not target.get("account_key") or
                        (member.get("account_key") or f"{member['platform']}:{member['platform_account_id']}") == target["account_key"])]
        if not matches:
            matches = [{"platform":target["platform"], "account_group":account_group,"account_ref":account_group,
                        "account_key":target.get("account_key"), "connector":resolve_platform(target["platform"]).connector,
                        "error":"Publisher 中未找到对应的启用账号"}]
        for member in matches:
            key = (member["platform"],member["account_ref"],member.get("account_key"),member.get("platform_account_id"))
            selected[key] = member
    return list(selected.values())
