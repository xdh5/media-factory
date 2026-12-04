"""作者风格蒸馏、本地档案保存与方法参考入口。"""

from typing import Literal

from ..infrastructure.author_styles import get_style, list_styles, set_default
from ..services.author_styles import prepare_style, save_style, read_methodology


def douyin_research_prepare_author_style(author: str, samples: list[dict], limit: int = 40) -> dict:
    """校验指定作者的完整样本，返回蒸馏指令、原始标签和来源指纹，由宿主分析。

    samples每项包含id、title、content和metadata；metadata须含作者主页或账号ID，可含作者名和原始发布标签。
    至少5篇，limit范围5到50，返回本次实际选用的完整样本；MCP不调用生成模型。
    """
    return prepare_style(author, samples, limit)


def douyin_research_manage_author_styles(action: Literal["list", "get", "save", "set_default"] = "list",
                                        author: str = "", samples: list[dict] | None = None,
                                        style_profile: dict | None = None, analysis_report: str = "",
                                        writing_skill: str = "", make_default: bool = False) -> dict:
    """管理本地作者风格。list列出档案，get读取档案，save校验并保存蒸馏结果，set_default设置本地默认作者。

    save须提交实际阅读的samples、包含来源指纹与原文依据的style_profile、完整analysis_report和writing_skill。
    结果存于data/douyin_research/author-styles/，包括报告、风格档案和写作技能；不上传数据库。
    author可用作者主页、账号ID、风格标识或唯一昵称；只在用户要求时设置make_default。
    """
    if action == "list":
        return list_styles()
    if action == "get":
        return get_style(author)
    if action == "set_default":
        return set_default(author)
    return save_style(author, samples, style_profile or {}, analysis_report, writing_skill, make_default)


def douyin_research_get_style_alchemy_reference(name: Literal["analysis-framework", "style-profile-schema", "writing-skill-template"]) -> dict:
    """读取本地随包提供的风格分析框架、档案规范或写作模板。"""
    return {"name": name, "content": read_methodology(name)}
