"""读取 D1 作者风格，为财经原创写作提供上下文。"""

from pathlib import Path

from tools.cloudflare.database.author_styles import get_author_style


def writing_context(author=""):
    """返回 D1 指定或默认作者的档案及财经写作要求。"""
    record = get_author_style(author)
    return {**record,
            "instructions": (Path('mcp/finance/prompts/editorial-write.md')).read_text(encoding="utf-8"),
            "review_instructions": (Path('mcp/finance/prompts/editorial-review.md')).read_text(encoding="utf-8"),
            "metadata_instructions": (Path('mcp/finance/prompts/editorial-metadata.md')).read_text(encoding="utf-8"),
            "mode": "write", "message": "宿主读取 D1 写作技能和风格档案后原创写作"}
