"""抖音研究作者名单：查看、添加和删除。"""

from __future__ import annotations

from media_factory_mcp.douyin_research.services.list_author_works import AuthorWorksError, resolve_author_nickname, resolve_author_profile
from media_factory_mcp.douyin_research.infrastructure.collection import add_source_author, list_source_authors, remove_source_author

from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.errors.mapping import _map_error


def finance_list_source_authors() -> dict:
    """查看抖音研究作者名单。按添加顺序返回主页、sec_user_id 和显示名。"""
    try:
        authors = list_source_authors()
    except Exception as extra:
        raise _map_error(extra) from extra
    return {"authors": authors, "author_count": len(authors)}


def finance_add_source_author(profile_url: str, display_name: str = "") -> dict:
    """添加或更新抖音研究作者。未指定显示名时获取昵称，获取失败则保存作者 ID。"""
    try:
        author = resolve_author_profile(profile_url)
        name = str(display_name or "").strip()
        nickname_error = ""
        if not name:
            try:
                name = resolve_author_nickname(author["profile_url"])
            except AuthorWorksError as extra:
                nickname_error = f"昵称获取失败，已使用作者 ID：{extra.message}"
            name = name or author["sec_user_id"]
        record = add_source_author(
            sec_user_id=author["sec_user_id"],
            profile_url=author["profile_url"],
            display_name=name,
        )
    except AuthorWorksError as extra:
        raise WorkflowStepError(extra.message, extra.details) from extra
    except Exception as extra:
        raise _map_error(extra) from extra
    result = {"author": record}
    if nickname_error:
        result["nickname_warning"] = nickname_error
    return result


def finance_remove_source_author(author: str) -> dict:
    """从抖音研究作者名单删除一位作者。author 可以是主页链接或 sec_user_id。"""
    try:
        resolved = resolve_author_profile(author)
        record = remove_source_author(resolved["sec_user_id"])
    except AuthorWorksError as extra:
        raise WorkflowStepError(extra.message, extra.details) from extra
    except Exception as extra:
        raise _map_error(extra) from extra
    return {"author": record}
