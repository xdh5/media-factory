"""Factory 抖音研究作者名单与本地存储。"""

import sqlite3
from contextlib import contextmanager

from tools.paths import PROJECT_DATA_ROOT

from media_analysis.services.list_author_works import (
    AuthorWorksError,
    resolve_author_nickname,
    resolve_author_profile,
)


@contextmanager
def database():
    """打开 Factory 独立保存的作者名单。"""
    directory = PROJECT_DATA_ROOT / "douyin-research"
    directory.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(directory / "authors.sqlite") as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("""
            CREATE TABLE IF NOT EXISTS authors (
                sec_user_id TEXT PRIMARY KEY, profile_url TEXT NOT NULL,
                display_name TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        yield connection


def list_source_authors() -> list[dict]:
    """按添加顺序读取作者名单。"""
    with database() as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM authors ORDER BY created_at, sec_user_id")]


def add_source_author(*, sec_user_id: str, profile_url: str, display_name: str) -> dict:
    """保存作者，重复添加时更新主页和显示名。"""
    with database() as connection:
        connection.execute(
            "INSERT INTO authors(sec_user_id,profile_url,display_name) VALUES(?,?,?) "
            "ON CONFLICT(sec_user_id) DO UPDATE SET profile_url=excluded.profile_url, "
            "display_name=excluded.display_name,updated_at=CURRENT_TIMESTAMP",
            (sec_user_id, profile_url, display_name),
        )
        return dict(connection.execute("SELECT * FROM authors WHERE sec_user_id=?", (sec_user_id,)).fetchone())


def remove_source_author(sec_user_id: str) -> dict:
    """删除指定作者。"""
    with database() as connection:
        row = connection.execute("SELECT * FROM authors WHERE sec_user_id=?", (sec_user_id,)).fetchone()
        if row is None:
            raise ValueError("作者不存在")
        connection.execute("DELETE FROM authors WHERE sec_user_id=?", (sec_user_id,))
        return dict(row)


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
