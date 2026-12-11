"""通过数据接口保存和读取作者风格档案。"""

from .client import _request


def list_author_styles() -> list[dict]:
    """列出已保存的作者风格档案。"""
    return _request("GET", "/v1/finance-author-styles")["records"]


def get_author_style(author: str = "") -> dict:
    """读取 D1 中指定作者或默认作者的完整风格档案。"""
    if not author.strip():
        return _request("GET", "/v1/finance-author-styles", query={"default": "1"})["record"]
    identity = author.strip().rstrip("/")
    matches = [record for record in list_author_styles()
               if identity in {record["author_id"].rstrip("/"), record["profile_url"].rstrip("/"),
                               record["profile_url"].rstrip("/").rsplit("/", 1)[-1]}
               or identity.lstrip("@") == record["display_name"].lstrip("@")]
    if len(matches) != 1:
        raise ValueError("D1 作者风格档案不存在或昵称不唯一，请使用作者主页或账号ID")
    return _request("GET", "/v1/finance-author-styles", query={"author_id": matches[0]["author_id"]})["record"]


def save_author_style(record: dict) -> dict:
    """新增或更新作者的风格档案、报告和写作 Skill。"""
    return _request("POST", "/v1/finance-author-styles", body=record)
