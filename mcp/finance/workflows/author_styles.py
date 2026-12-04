"""作者风格蒸馏、存档与写作上下文的 MCP 入口。"""

from typing import Literal

from media_factory_mcp.infrastructure.database.client import _request
from ..services.author_styles import prepare_style, save_style, get_style, writing_context, read_methodology, _resolve_saved_author


def finance_prepare_author_style(author: str, samples: list[dict], limit: int = 40) -> dict:
    """使用本次提供的完整样本准备蒸馏输入，author须对应样本作者。

    samples每项包含id、title、content和metadata；metadata包含作者名、主页或账号ID及原始发布文案。
    返回样本指纹、原始标签和蒸馏方法；宿主负责分析，不调用生成模型。
    """
    return prepare_style(author, samples, limit)


def finance_manage_author_styles(action: Literal["list", "get", "save", "set_default", "write"] = "list",
                                 author: str = "", samples: list[dict] | None = None,
                                 style_profile: dict | None = None, analysis_report: str = "",
                                 writing_skill: str = "", make_default: bool = False) -> dict:
    """管理任意作者的风格档案、分析报告和写作Skill。save使用本次提供的完整samples校验五维和原始话题依据，不保存样本原文；write读取已保存档案，不依赖样本。"""
    if action == "list":
        return _request("GET", "/v1/finance-author-styles")
    if action == "get":
        return get_style(author)
    if action == "save":
        return save_style(author, samples, style_profile or {}, analysis_report, writing_skill, make_default)
    if action == "set_default":
        _request("POST", "/v1/finance-author-styles", body={"action": "set_default", "author_id": _resolve_saved_author(author)})
        return get_style()
    return writing_context(author)


def finance_get_style_alchemy_reference(name: Literal["analysis-framework", "style-profile-schema", "writing-skill-template"]) -> dict:
    """读取固定版本的Style Alchemy分析框架、档案规范或写作模板。"""
    return {"name": name, "content": read_methodology(name)}
