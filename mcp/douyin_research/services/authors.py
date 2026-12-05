"""通过 Cloudflare D1 管理抖音研究作者名单。"""

from tools.cloudflare.database.client import _request

from media_analysis.services.list_author_works import (
    AuthorWorksError,
    resolve_author_nickname,
    resolve_author_profile,
)


def list_source_authors() -> list[dict]:
    """按添加顺序读取 Cloudflare 中的作者名单。"""
    return _request("GET", "/v1/finance-source-authors")["authors"]


def add_source_author(*, sec_user_id: str, profile_url: str, display_name: str) -> dict:
    """保存作者，重复添加时更新主页和非空显示名。"""
    return _request("POST", "/v1/finance-source-authors", body={
        "sec_user_id": sec_user_id, "profile_url": profile_url, "display_name": display_name,
    })["author"]


def remove_source_author(sec_user_id: str) -> dict:
    """从 Cloudflare 作者名单中删除指定账号。"""
    return _request("DELETE", "/v1/finance-source-authors", body={"sec_user_id": sec_user_id})["author"]


def analysis_list_source_authors() -> dict:
    """按添加顺序返回作者主页、账号标识和显示名。"""
    authors = list_source_authors()
    return {"authors": authors, "author_count": len(authors)}


def analysis_add_source_author(profile_url: str, display_name: str = "") -> dict:
    """保存作者主页和显示名；昵称不可读取时保留账号标识。"""
    author = resolve_author_profile(profile_url)
    name = display_name.strip()
    nickname_error = ""
    if not name:
        try:
            name = resolve_author_nickname(author["profile_url"])
        except AuthorWorksError as error:
            nickname_error = f"昵称获取失败，已使用作者 ID：{error.message}"
        name = name or author["sec_user_id"]
    record = add_source_author(
        sec_user_id=author["sec_user_id"],
        profile_url=author["profile_url"],
        display_name=name,
    )
    result = {"author": record}
    if nickname_error:
        result["nickname_warning"] = nickname_error
    return result


def analysis_remove_source_author(author: str) -> dict:
    """按主页或账号标识删除作者。"""
    resolved = resolve_author_profile(author)
    return {"author": remove_source_author(resolved["sec_user_id"])}
