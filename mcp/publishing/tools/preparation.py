"""通用发布查重和参数准备工具。"""

from tools.publishing.publications import prepare_publications


def register_tools(mcp) -> None:
    """注册通用准备工具，业务规则由调用方提供。"""
    @mcp.tool()
    def publishing_prepare_publications(entries: list[dict]) -> dict:
        """为本次所有账号统一查重、检查账号、传输素材、组装并校验发布参数，需要公开链接时自动上传本地视频，不执行发布。

        Args:
            entries: 每条为一个账号的一条发布内容，包含：
                account_group、platform、publish_mode、publish_at；
                account：account_ref、platform_account_id、connector，以及已有的 account_key、
                    connector_account_id、credential_ref 等授权引用，不传凭据内容；
                record：business_line、run_id、publication_id、platform、content_part、title，
                    可选 publication_id_aliases；这里的 platform 是保存回执使用的平台标识；
                parameters：明确的 Publisher 参数，如标题、正文、标签、封面和各项开关；
                    财经只传媒体和发布设置，record.title 保留生产记录原题。财经标题、短标题、
                    描述、标签、文章及三张插图、微头条正文由工具从本期定稿读取并校验，
                    不在 parameters 或 assets 中提供这些字段。微头条仍需指定 image_path。
                assets：可选下载清单，每项写 object_key、destination_path、overwrite；
                    可用 parameter 将下载路径填入 file、thumbnail_path、article_path 等参数。
                    read_as 默认 path；传 text 读取完整文本作为参数，传 json 时用 json_field
                    指定顶层字段，例如从清单中读取正文。参数名称与读取方式由调用方指定。
                发布时间、配图、首发等选择都由调用方明确传入，不提供业务默认值。
        Returns:
            完整准备结果包含 publications、records、existing、assets、uploads；
            将整份结果作为 publishing_start_batch 的 prepared 参数提交。全部账号通过才传输素材，失败返回 blocked、
            问题账号和检测错误。所有项均已发布时返回空清单，不检查账号或下载。
        """
        from tools.publishing._errors import PublishAccountGroupError
        try:
            return prepare_publications(entries)
        except PublishAccountGroupError as error:
            return {"status": "blocked", "all_accounts_ready": False, "error": str(error), **error.details}
