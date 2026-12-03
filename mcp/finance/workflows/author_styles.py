"""作者风格蒸馏、存档与写作上下文的 MCP 入口。"""

from typing import Literal

from tools.database.client import _request
from ..services.author_styles import prepare_style, save_style, get_style, writing_context, read_methodology, _resolve_saved_author


def finance_list_writing_case_authors() -> dict:
    """列出完整案例库中的作者、主页标识和样本数，不限于采集作者名单。"""
    return _request("GET", "/v1/finance-writing-cases", query={"authors": "1"})


def finance_prepare_author_style(author: str, case_ids: list[str] | None = None, limit: int = 40) -> dict:
    """按作者准备完整样本、原始有序话题、来源指纹与Style Alchemy方法，交由宿主蒸馏；不调用模型。author可填主页、账号ID或唯一昵称。"""
    return prepare_style(author, case_ids, limit)


def finance_manage_author_styles(action: Literal["list", "get", "save", "set_default", "write"] = "list",
                                 author: str = "", case_ids: list[str] | None = None,
                                 style_profile: dict | None = None, analysis_report: str = "",
                                 writing_skill: str = "", make_default: bool = False) -> dict:
    """管理任意作者的风格档案、分析报告和写作Skill。save校验样本、五维及原始话题依据；write返回指定或默认风格的正文与标签定稿输入。"""
    if action == "list":
        return _request("GET", "/v1/finance-author-styles")
    if action == "get":
        return get_style(author)
    if action == "save":
        return save_style(author, case_ids, style_profile or {}, analysis_report, writing_skill, make_default)
    if action == "set_default":
        _request("POST", "/v1/finance-author-styles", body={"action": "set_default", "author_id": _resolve_saved_author(author)})
        return get_style()
    return writing_context(author)


def finance_get_style_alchemy_reference(name: Literal["analysis-framework", "style-profile-schema", "writing-skill-template"]) -> dict:
    """读取固定版本的Style Alchemy分析框架、档案规范或写作模板。"""
    return {"name": name, "content": read_methodology(name)}
