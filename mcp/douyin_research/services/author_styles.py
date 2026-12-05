"""校验作者归属并保存蒸馏结果。"""

from tools.cloudflare.database.author_styles import list_author_styles, save_author_style

from .authors import list_source_authors


def save_distilled_author_style(
    *,
    profile_url: str,
    style_profile: dict,
    analysis_report: str,
    writing_skill: str,
    sample_manifest: list[dict],
    make_default: bool = False,
) -> dict:
    """将媒体分析 MCP 的蒸馏结果关联到已登记的抖音作者并写入 D1。"""
    matches = [
        author for author in list_source_authors()
        if profile_url.strip().rstrip("/") in {
            author["profile_url"].strip().rstrip("/"),
            author["sec_user_id"].strip(),
        }
    ]
    if len(matches) != 1:
        raise ValueError("作者主页未登记或无法唯一匹配，请先用 analysis_manage_authors 添加作者")
    if len(sample_manifest) < 5 or len(sample_manifest) > 50:
        raise ValueError("蒸馏作品清单须为5到50篇")
    if style_profile.get("sample_count") != len(sample_manifest):
        raise ValueError("风格档案中的样本数量与作品清单不一致")
    if style_profile.get("source_manifest") != sample_manifest:
        raise ValueError("风格档案来源指纹与作品清单不一致")

    author = matches[0]
    saved = save_author_style({
        "author_id": author["sec_user_id"],
        "display_name": author["display_name"],
        "profile_url": author["profile_url"],
        "style_profile": style_profile,
        "analysis_report": analysis_report,
        "writing_skill": writing_skill,
        "sample_manifest": sample_manifest,
        "make_default": make_default,
    })
    return {
        **saved,
        "display_name": author["display_name"],
        "profile_url": author["profile_url"],
        "sample_count": len(sample_manifest),
        "is_default": make_default or any(
            row["author_id"] == author["sec_user_id"] and row["is_default"]
            for row in list_author_styles()
        ),
    }
