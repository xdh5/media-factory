"""小红书当前浏览器账号的发布工具。"""

from tools.publishing import xiaohongshu


def register_tools(mcp) -> None:
    """注册使用 Publisher 油猴脚本的小红书工具。"""

    @mcp.tool()
    def publishing_xiaohongshu_preview(publish_date: str, business_line: str, content_kinds: list[str],
                                       account_id: str | None = None, publish_at: str | None = None,
                                       split_kinds: list[str] | None = None) -> dict:
        """按计划日期、业务和版本只读查询 D1。提供真实账号 ID 后查重，缺省时仅预览。
        split_kinds 指定需检查旧版两段完整性的版本。publish_at 为带时区预约时间，留空立即发布。
        返回 pending、existing、missing_versions 和 deduplication_complete。
        """
        return xiaohongshu.build_plan(publish_date, business_line, content_kinds, account_id, publish_at, split_kinds)

    @mcp.tool()
    def publishing_xiaohongshu_prepare(publish_date: str, business_line: str, content_kinds: list[str],
                                       account_id: str, all_accounts_verified: bool, ai_generated: bool,
                                       publish_at: str | None = None, split_kinds: list[str] | None = None,
                                       titles: dict[str, str] | None = None) -> dict:
        """宿主在真实发布页核实全部目标账号后传 all_accounts_verified=true 和当前账号 ID。
        其余筛选参数同预览，ai_generated 指定是否声明 AI 合成，titles 按 publication_id 提供精简标题。
        重新查重，恢复待发视频并生成 plan_id。缺少版本返回 blocked，全已发返回 skipped。
        """
        if not all_accounts_verified or not account_id.strip():
            raise ValueError("请先核实全部目标账号登录状态并提供真实小红书账号 ID")
        plan = xiaohongshu.build_plan(publish_date, business_line, content_kinds, account_id.strip(),
                                     publish_at, split_kinds)
        return xiaohongshu.prepare_plan(plan, ai_generated, titles)

    @mcp.tool()
    def publishing_xiaohongshu_start(plan_id: str) -> dict:
        """启动 Publisher 本机服务。从 state_path 本地读取 connect_url 并连接油猴面板，勿公开令牌。
        仅启动传输服务，核对任务后由油猴面板开始发布。
        """
        return xiaohongshu.start_session(plan_id)

    @mcp.tool()
    def publishing_xiaohongshu_status(plan_id: str) -> dict:
        """读取脚本执行状态，observed_success 仍须到官方内容管理核实，结果不明禁止重发。"""
        return xiaohongshu.session_status(plan_id)

    @mcp.tool()
    def publishing_xiaohongshu_stop(plan_id: str) -> dict:
        """队列结束后关闭本机传输服务并保留状态，无法撤销平台预约。"""
        return xiaohongshu.session_status(plan_id, stop=True)

    @mcp.tool()
    def publishing_xiaohongshu_record(plan_id: str, results: list[dict]) -> dict:
        """只登记平台核实的成功项。每项包含 publication_id、content_part、account_id、title、
        status（published 或 scheduled）、带时区的 publish_at，以及 external_id 或 external_url。
        写入 D1 失败时仅重试登记。
        """
        return xiaohongshu.record_verified_results(plan_id, results)
