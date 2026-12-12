"""小红书当前浏览器账号的发布工具。"""

from tools.publishing import xiaohongshu


def register_tools(mcp) -> None:
    """注册使用 Publisher 油猴脚本的小红书工具。"""

    @mcp.tool()
    def publishing_xiaohongshu_preview(publish_date: str, business_line: str, content_kinds: list[str],
                                       account_id: str | None = None, publish_at: str | None = None,
                                       split_kinds: list[str] | None = None,
                                       use_recommended_hashtags: bool = False) -> dict:
        """按计划日期、业务和版本只读查询 D1。缺省按平台查重，提供真实账号 ID 时按账号查重。
        split_kinds 指定需检查旧版两段完整性的版本。publish_at 为带时区预约时间，留空立即发布。
        use_recommended_hashtags 为真时省略成片标签，由油猴选择四个网页推荐话题。
        返回 pending、existing、missing_versions 和 deduplication_complete。
        """
        return xiaohongshu.build_plan(publish_date, business_line, content_kinds, account_id,
                                      publish_at, split_kinds, use_recommended_hashtags)

    @mcp.tool()
    def publishing_xiaohongshu_prepare(publish_date: str, business_line: str, content_kinds: list[str],
                                       account_id: str | None = None,
                                       publish_at: str | None = None, split_kinds: list[str] | None = None,
                                       titles: dict[str, str] | None = None,
                                       use_recommended_hashtags: bool = False) -> dict:
        """用户保证默认浏览器已登录，无需检查浏览器或填写账号。
        use_recommended_hashtags 为真时由油猴选择四个网页推荐话题。其余筛选参数同预览，titles 按 publication_id 提供精简标题。
        重新查重，恢复待发视频并生成 plan_id。缺少版本返回 blocked，全已发返回 skipped。
        """
        plan = xiaohongshu.build_plan(publish_date, business_line, content_kinds, account_id,
                                     publish_at, split_kinds, use_recommended_hashtags)
        return xiaohongshu.prepare_plan(plan, titles)

    @mcp.tool()
    def publishing_xiaohongshu_start(plan_id: str) -> dict:
        """Factory 启动本机服务并请求系统默认浏览器打开发布页，油猴自动领取并发布。仅在用户要求发布时调用，禁止宿主操作浏览器。
        五分钟未领取则失效，通过状态工具跟进，禁止重复启动。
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
    def publishing_xiaohongshu_sync(plan_id: str) -> dict:
        """仅补写本地已观察到成功的小红书网页回执，不上传视频或重复提交。"""
        return xiaohongshu.sync_observed_results(plan_id)

    @mcp.tool()
    def publishing_xiaohongshu_record(plan_id: str, results: list[dict]) -> dict:
        """只登记平台核实的成功项。每项包含 publication_id、content_part、account_id、title、
        status（published 或 scheduled）、带时区的 publish_at，以及 external_id 或 external_url。
        写入 D1 失败时仅重试登记。
        """
        return xiaohongshu.record_verified_results(plan_id, results)
