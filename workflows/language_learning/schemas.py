"""语言学习生产工作流的输入与结果结构。"""

from typing import TypedDict

class ProductionCheck(TypedDict):
    """所选语言是否已有成片。"""

    # 查询使用的计划日期。
    publish_date: str
    # 查询的目标语言代码。
    target_languages: list[str]
    # 所选语言已存在成片时为真。
    has_output: bool


class ProductionResult(TypedDict):
    """工作流完成制作和交付后的结果。"""

    # 本次生产批次标识。
    run_id: str
    # 成片和发布内容的清单。
    manifest: dict
    # 清单及相关文件的远端存储地址。
    r2: dict
    # 已登记的成片数据库记录。
    production_outputs: list[dict]
    # 本批词包的主题。
    topic: str
