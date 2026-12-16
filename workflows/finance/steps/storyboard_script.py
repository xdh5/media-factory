"""解析分镜台词，并核对定稿正文。"""

from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.parameters import SHOT_MAX_NARRATION_LENGTH


def read_storyboard_script(article: str, storyboard: str) -> list[tuple[str, str, str]]:
    """按镜头返回台词、画面描述和关键词，兼容旧稿的两列分镜。"""
    rows = [row.split("|") for row in storyboard.splitlines() if row.strip()]
    if all(len(row) == 2 for row in rows):
        paragraphs = [line for line in article.splitlines() if line.strip()]
        if len(paragraphs) != len(rows):
            raise WorkflowStepError("旧版分镜与台词数量不一致")
        rows = [[text, *row] for text, row in zip(paragraphs, rows)]

    shots = []
    for index, fields in enumerate(rows, 1):
        if len(fields) != 3 or not all(field.strip() for field in fields):
            raise WorkflowStepError(f"第{index}镜格式应为：台词|画面描述|搜索关键词")
        text, description, keywords = (field.strip() for field in fields)
        if len(text) > SHOT_MAX_NARRATION_LENGTH:
            raise WorkflowStepError(f"第{index}镜台词超过{SHOT_MAX_NARRATION_LENGTH}字")
        shots.append((text, description, keywords))
    narration = "".join(text for text, _, _ in shots)
    if "".join(narration.split()) != "".join(article.split()):
        raise WorkflowStepError("分镜台词须按顺序完整保留正文，包括标点")
    return shots
