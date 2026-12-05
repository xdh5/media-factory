"""抖音研究 MCP 工具的输入和返回模型。"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, JsonValue, StringConstraints

AuthorAction = Literal["list", "add", "remove"]
ProfileUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
SampleManifest = Annotated[list[dict[str, JsonValue]], Field(min_length=5, max_length=50)]


class AuthorRecord(BaseModel):
    """作者数据库中的一条抖音作者记录。"""

    sec_user_id: str = Field(description="抖音作者账号标识")
    profile_url: str = Field(description="抖音作者主页")
    display_name: str = Field(description="作者显示名")
    created_at: str = Field(description="加入作者库的时间")
    updated_at: str = Field(description="作者记录更新时间")


class AuthorListResult(BaseModel):
    """抖音作者名单。"""

    authors: list[AuthorRecord] = Field(description="作者记录")
    author_count: int = Field(description="作者数量")


class AuthorManagementResult(AuthorListResult):
    """作者增删后的名单和变更结果。"""

    action: AuthorAction = Field(description="执行的操作")
    author: AuthorRecord | None = Field(description="本次新增、更新或删除的作者")
    nickname_warning: str | None = Field(description="未能读取平台昵称时的说明")


class AuthorStyleSaveResult(BaseModel):
    """风格蒸馏结果的入库回执。"""

    saved: bool = Field(description="是否保存成功")
    author_id: str = Field(description="关联的抖音作者账号标识")
    display_name: str = Field(description="作者库中的显示名")
    profile_url: str = Field(description="作者库中的主页")
    sample_count: int = Field(description="本次蒸馏使用的作品数量")
    is_default: bool = Field(description="是否设为默认作者")
