"""将已蒸馏的作者风格结果保存到 Cloudflare D1。"""

from typing import Annotated

from mcp.types import ToolAnnotations
from pydantic import Field, JsonValue

from ..server import mcp
from ..services.author_styles import save_distilled_author_style
from .schemas import AuthorStyleSaveResult, ProfileUrl, SampleManifest


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def analysis_save_author_style_to_database(
    profile_url: Annotated[ProfileUrl, Field(description="已登记在抖音作者库中的作者主页。")],
    style_profile: Annotated[dict[str, JsonValue], Field(description="蒸馏完成的结构化风格档案。")],
    analysis_report: Annotated[str, Field(min_length=1, max_length=80000, description="作者风格分析报告。")],
    writing_skill: Annotated[str, Field(min_length=1, max_length=50000, description="按作者风格编写的完整写作 Skill。")],
    sample_manifest: Annotated[SampleManifest, Field(description="蒸馏使用的作品清单，至少5篇，需带作品标识及来源指纹。")],
    make_default: Annotated[bool, Field(description="是否将该作者设为默认风格，默认 false。")] = False,
) -> AuthorStyleSaveResult:
    """把蒸馏完成的风格档案、分析报告和写作 Skill 保存到 D1。

    入参：
        profile_url：已通过 analysis_manage_authors 登记的作者主页。
        style_profile：媒体分析 MCP 返回的结构化风格档案。
        analysis_report：媒体分析 MCP 返回的分析报告。
        writing_skill：媒体分析 MCP 返回的写作 Skill。
        sample_manifest：本次蒸馏的作品标识和来源指纹。
        make_default：是否设为默认作者，默认 false。

    出参：
        返回 saved、author_id、display_name、profile_url、sample_count 和 is_default。
        author_id 使用作者库中的 sec_user_id；未登记的主页不会入库。
    """
    return AuthorStyleSaveResult(**save_distilled_author_style(
        profile_url=profile_url,
        style_profile=style_profile,
        analysis_report=analysis_report,
        writing_skill=writing_skill,
        sample_manifest=sample_manifest,
        make_default=make_default,
    ))
