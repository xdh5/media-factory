"""查看 Cloudflare D1 中的发布账号组。"""

from ..server import mcp
from tools.publishing.accounts import list_account_groups


@mcp.tool()
def publishing_list_account_groups(account_group: str | None = None, platforms: list[str] | None = None) -> dict:
    """从 Cloudflare D1 查询启用的账号组及成员，头条账号展开为视频、文章和微头条。

    Args:
        account_group: 指定账号组名称，省略时查看全部账号组。
        platforms: 平台标识列表，省略时查看全部平台。
    Returns:
        groups：账号组及成员，包含平台、账号标识、会话和授权引用，可作为准备清单的 account。
            不返回凭据内容，不检查登录。
    """
    data = list_account_groups(account_group, platforms)
    return {"groups":[{"name":group["name"],"members":[{key:row.get(key) for key in (
        "platform","account_key","account_ref","display_name","platform_account_id","connector",
        "connector_account_id","credential_ref","account_id","group_code","identity_required") if key in row}
        for row in group["members"]]} for group in data["groups"]]}
