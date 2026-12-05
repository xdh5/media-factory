"""抖音研究 MCP 工具的输入和返回模型。"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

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


class DouyinWorkInput(BaseModel):
    """抖音研究 MCP 返回的作品及平台指标。"""

    model_config = ConfigDict(extra="allow")

    work_id: str = Field(description="抖音作品 ID")
    title: str = Field(description="作品标题")
    published_at: str = Field(description="作品发布时间，需包含时区")


class PublicationRecord(BaseModel):
    """与抖音作品匹配的平台发布记录。"""

    publication_id: str = Field(description="发布记录 ID")
    business_line: str = Field(description="发布记录所属业务线")
    run_id: str = Field(description="生产批次")
    content_part: int = Field(description="内容分段序号")
    account_id: str = Field(description="平台账号 ID")
    title: str = Field(description="发布标题")
    publish_at: str = Field(description="计划或实际发布时间")
    status: str = Field(description="发布状态")
    external_id: str | None = Field(description="平台作品 ID")
    external_url: str | None = Field(description="平台作品链接")


class DouyinWorkPublicationMatch(BaseModel):
    """单条抖音作品的发布记录匹配结果。"""

    work: DouyinWorkInput = Field(description="原始作品数据，保留平台指标")
    match_status: Literal["matched", "publication_missing", "publication_ambiguous"] = Field(description="匹配、没有发布记录或存在多条候选记录")
    matched_by: Literal["work_id", "title_and_beijing_date"] | None = Field(description="按作品 ID 或标题与北京时间日期匹配")
    publication: PublicationRecord | None = Field(description="匹配到的发布记录")


class DouyinPublicationMatchResult(BaseModel):
    """抖音作品与发布记录的匹配结果。"""

    work_count: int = Field(description="提交的作品数量")
    matched_count: int = Field(description="成功匹配的作品数量")
    works: list[DouyinWorkPublicationMatch] = Field(description="逐条作品匹配结果")
