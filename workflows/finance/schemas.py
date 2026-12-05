"""财经生产任务状态与交付结果结构。"""

from typing import TypedDict


class ProductionState(TypedDict, total=False):
    """后台制作任务保存的当前阶段和输入定位信息。"""

    # 本次生产任务编号。
    workflow_id: str
    # 日期对应的生产批次。
    run_id: str
    # 北京时间计划日期。
    publish_date: str
    # 同一天第几条内容。
    content_part: int
    # 领取稿件、准备、合成或完成阶段。
    stage: str
    # 本次领取的原稿信息。
    source: dict
    # 原稿占用凭据。
    reservation: dict
    # 本次定稿的本地文件路径。
    draft_path: str
    # 图片与运镜清单路径。
    material_manifest_path: str


class ProductionResult(TypedDict):
    """完整制作任务完成后的交付信息。"""

    # 成片和配套资产的制作结果。
    manifest: dict
    # 远端存储的地址与定位信息。
    r2: dict
    # 已写入数据库的成片记录。
    production_outputs: list[dict]
