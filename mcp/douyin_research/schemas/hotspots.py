"""热点工具共用的结构化返回模型。"""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field


class HotspotRankingItem(BaseModel):
    """热榜中的一条热点。"""

    rank: int = Field(ge=1, description="条目在本次平台榜单中的位置，从1开始")
    id: str = Field(description="平台提供的热点标识")
    title: str = Field(description="平台显示的热点标题或问题标题")
    hot: int | None = Field(ge=0, description="转换为整数的热度值；平台未提供数值时为null")
    hot_text: str | None = Field(description="平台原始热度文本，例如1134.9万或836 万热度；未提供时为null")
    url: str = Field(description="查看该热点的链接，指向平台热点页、搜索页或问题页")
    tag: str | None = Field(description="平台提供的条目标记，例如置顶、新或hot；未提供时为null")


class HotspotRankingResult(BaseModel):
    """单个平台本次查询的榜单结果。"""

    platform: Literal["douyin", "kuaishou", "bilibili", "zhihu"] = Field(description="平台标识")
    name: str = Field(description="平台中文名称")
    board: str = Field(description="本次查询的榜单名称")
    source_url: str = Field(description="本次榜单的数据来源地址")
    fetched_at: AwareDatetime = Field(description="本次采集完成时间，使用带时区的ISO 8601格式，以UTC返回")
    total: int = Field(ge=1, description="本次从平台取得的完整榜单条数，按limit截取前统计")
    returned: int = Field(ge=1, le=100, description="本次实际返回的条数，等于items长度")
    items: list[HotspotRankingItem] = Field(description="按平台原榜单顺序排列的热点条目")
