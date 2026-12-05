"""通过数据接口保存和读取作者风格档案。"""

from .client import _request


def list_author_styles() -> list[dict]:
    """列出已保存的作者风格档案。"""
    return _request("GET", "/v1/finance-author-styles")["records"]


def save_author_style(record: dict) -> dict:
    """新增或更新作者的风格档案、报告和写作 Skill。"""
    return _request("POST", "/v1/finance-author-styles", body=record)
