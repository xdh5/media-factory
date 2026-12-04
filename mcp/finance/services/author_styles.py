"""读取本地作者风格，为财经原创写作提供上下文。"""

from tools.resources import package_resource_path
from media_factory_mcp.douyin_research.infrastructure.author_styles import get_style


def writing_context(author=""):
    """返回本地指定或默认作者的档案及财经写作要求。"""
    record = get_style(author)
    return {**record,
            "instructions": package_resource_path("media_factory_mcp", "finance", "prompts", "editorial-write.md").read_text(encoding="utf-8"),
            "metadata_instructions": package_resource_path("media_factory_mcp", "finance", "prompts", "editorial-metadata.md").read_text(encoding="utf-8"),
            "mode": "write", "message": "宿主读取本地写作技能和风格档案后原创写作"}
