"""通过 Publisher 检查真实发布页并整理账号状态。"""

from __future__ import annotations



from ._constants import (
    MEDIA_PUBLISHER_CODE_PLATFORMS,
    MEDIA_PUBLISHER_PLATFORM_CODES,
)
from .concurrency import browser_lock_key, publication_lock
from .publisher_cli import query_publisher_accounts


def probe_browser_accounts(account_refs: list[str], *, publish_target: str) -> list:
    """每次打开指定目标的真实发布页，不保存登录状态缓存。"""
    rows = []
    for group in account_refs:
        with publication_lock(browser_lock_key(group, publish_target)):
            payload = query_publisher_accounts(group, publish_target=publish_target)
        rows.extend(payload if isinstance(payload, list) else payload["accounts"])
    return rows


def list_publisher_accounts(*, rows: list) -> list[dict]:
    accounts = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        raw_platform = str(item.get("pt") or item.get("platform") or "").strip()
        platform = MEDIA_PUBLISHER_CODE_PLATFORMS.get(raw_platform, raw_platform)
        group = str(item.get("phone") or item.get("account_group") or item.get("group") or "").strip()
        if platform not in MEDIA_PUBLISHER_PLATFORM_CODES or not group:
            continue
        if item.get("loggedIn") is not True or item.get("realSessionProbe") is not True or item.get("hostReviewed"):
            continue
        accounts.append({
            "platform": platform,
            "connector": "media-publisher",
            "account_id": group,
            "account_ref": group,
            "display_name": str(item.get("name") or item.get("title") or group),
            "login_status": "connected" if item.get("loggedIn") is True else str(item.get("status") or item.get("login_status") or "unknown"),
            "checked_at": item.get("checkedAt"),
            "real_session_probe": True,
            "raw": item,
        })
    return accounts


def list_publisher_login_states(*, rows: list) -> list[dict]:
    """返回真实发布页检测结果，明确区分需要登录和检测失败。"""
    states = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        raw_platform = str(item.get("pt") or item.get("platform") or "").strip()
        platform = MEDIA_PUBLISHER_CODE_PLATFORMS.get(raw_platform, raw_platform)
        account_ref = str(item.get("phone") or item.get("account_group") or item.get("group") or "").strip()
        if platform not in MEDIA_PUBLISHER_PLATFORM_CODES or not account_ref:
            continue
        logged_in = item.get("loggedIn") if item.get("realSessionProbe") is True else None
        login_required = item.get("loginRequired") is True
        states.append({
            "platform": platform,
            "account_ref": account_ref,
            "logged_in": logged_in,
            "status": "connected" if logged_in is True else "login_required" if login_required else "error",
            "reason": str(item.get("reason") or ""),
            "checked_at": item.get("checkedAt"),
            "real_session_probe": item.get("realSessionProbe") is True,
            "login_required": login_required,
            "screenshot_path": item.get("screenshotPath"),
            "current_url": item.get("currentUrl"),
            "login_tool": "login" if login_required else None,
        })
    return states
