"""查询成片和已发布记录。"""

from tools.cloudflare.database.production_records import list_production_outputs
from tools.cloudflare.database.publication_records import list_publication_records


def register_tools(mcp) -> None:
    """向传入的 FastMCP 实例注册成片与发布历史查询。"""
    @mcp.tool()
    def publishing_list_outputs(publish_date: str | None = None, business_line: str | None = None,
                                  source: str | None = None) -> dict:
        """查看已保存的成片，不下载文件。

        Args:
            publish_date: 计划日期，格式为 YYYY-MM-DD；省略时不按日期筛选。
            business_line: 业务标签，省略时查询全部业务。
            source: 产物来源，省略时不筛选来源。
        Returns:
            records：成片记录，包含 production_id、run_id、业务标签、版本和素材地址。
        """
        return {"records": list_production_outputs(publish_date=publish_date, business_line=business_line, source=source)}


    @mcp.tool()
    def publishing_list_publications(business_line: str | None = None, platform: str | None = None,
                                       publish_date: str | None = None, run_id: str | None = None) -> dict:
        """查看哪些内容已经发布或预约。

        Args:
            business_line: 业务标签，省略时查询全部业务。
            platform: 平台标识，省略时查询全部平台。
            publish_date: 实际发布或预约日期，格式为 YYYY-MM-DD。
            run_id: 生产批次标识，用于查找同批成片的回执。
        Returns:
            records：发布记录，包含产物、平台、账号、状态、发布时间和平台作品标识。
        """
        return {"records": list_publication_records(business_line=business_line, platform=platform,
                                                   publish_date=publish_date, run_id=run_id)}
