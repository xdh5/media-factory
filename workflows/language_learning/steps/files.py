"""语言学习成片使用的文件名规则。"""


def safe_filename(value: str) -> str:
    """替换系统不允许出现在文件名中的字符。"""
    invalid = '<>:"/\\|?*'
    name = "".join("_" if character in invalid else character for character in str(value or "").strip())
    name = name.rstrip(" .")
    if not name:
        raise ValueError("标题为空，无法生成文件名")
    return name
