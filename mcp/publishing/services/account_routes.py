"""读取数据库中的账号对应关系，共用 Publisher 的账号检查。"""

from tools.database.account_groups import list_publishing_account_groups
from media_factory_mcp.publishing.services.accounts import check_accounts
from media_factory_mcp.publishing.services._errors import PublishAccountGroupError
from publishing.platforms import resolve_platform


def configured_account_routes(account_group: str, business_line: str, platforms: list[str]) -> list[dict]:
    """按调用方明确指定的账号组、业务标签和平台读取启用成员。"""
    requested = {resolve_platform(platform).code for platform in platforms}
    data = list_publishing_account_groups(business_line=business_line)
    group = next((row for row in data["groups"] if row["name"] == account_group and row["enabled"]), None)
    if group is None:
        raise PublishAccountGroupError(f"找不到业务 {business_line} 的启用账号组“{account_group}”")
    members = [{**row, "account_group": account_group} for row in data["members"]
               if row["group_code"] == group["code"] and row["enabled"] and row["platform"] in requested]
    missing = requested - {row["platform"] for row in members}
    if missing:
        raise PublishAccountGroupError("目标平台缺少启用账号：" + ", ".join(sorted(missing)))
    return members


def resolve_account_group(account_group: str, business_line: str, platforms: list[str], progress=None) -> list[dict]:
    """读取指定成员并检查本次全部目标账号，检查失败时整批拒绝。"""
    return check_accounts(configured_account_routes(account_group, business_line, platforms), progress)
