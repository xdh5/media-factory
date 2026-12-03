"""语言学习工具的参数约束与业务回执模型。"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, JsonValue, StringConstraints

LearningMode = Literal["en-zh", "en-ko"]
VideoFormat = Literal["standard", "quiz"]
Topic = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z]+$"), Field(description="一个英文类别词，例如Kitchen；作为词包主题")]
PackId = Annotated[str, Field(pattern=r"^language-pack-[a-f0-9]{32}$", description="prepare_pack返回的词包标识")]
PublishDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="北京时间计划发布日期，格式为YYYY-MM-DD")]
TaskPath = Annotated[str, Field(min_length=1, description="启动工具返回的task_path，传入同一MCP工作目录中的任务文件路径")]
SubjectSheetPath = Annotated[str, Field(min_length=1, description="宿主生成的透明PNG主体图在MCP运行环境中的文件路径")]


class PromptInstructions(BaseModel):
    """宿主执行的提示词。"""

    system_prompt: str = Field(description="系统提示词")
    user_prompt: str = Field(description="本步骤的任务提示词")


class VocabularyPrompt(PromptInstructions):
    topic: str = Field(description="本次英文主题")
    learning_modes: list[LearningMode] = Field(description="需要生成的语言方向")
    recent_words: list[str] = Field(description="新词比例校验使用的近期英语词库")
    word_history_days: int = Field(description="词汇历史统计天数")
    minimum_new_words: int = Field(description="十个词中至少需要的新词数量")


class VocabularyWord(BaseModel):
    english: str = Field(min_length=1, description="英语单词或常用短语")
    chinese: str = Field(min_length=1, description="简体中文释义")
    korean: str = Field(min_length=1, description="目标语言词语；中英方向为中文，韩英方向为韩语")
    romanization: str = Field(min_length=1, description="中文带声调拼音或以半角连字符分隔音节的韩语罗马音")


class BilingualVocabulary(BaseModel):
    topic_english: str = Field(alias="_topic_english", description="词表的英文主题")
    en_zh: list[VocabularyWord] = Field(alias="en-zh", min_length=10, max_length=10, description="十个中英词条，按主体图顺序排列")
    en_ko: list[VocabularyWord] = Field(alias="en-ko", min_length=10, max_length=10, description="同一组十个概念的韩英词条，顺序与中英词表一致")


class VisualLayout(BaseModel):
    boxes: list[Annotated[list[Annotated[int, Field(ge=0, le=1000)]], Field(min_length=4, max_length=4)]] = Field(
        min_length=10, max_length=10, description="十个主体框，按上排左到右、下排左到右排列；每框为0～1000相对坐标的[左,上,右,下]")
    reason: str = Field(default="", description="主体定位说明")


class SubjectSheetReview(BaseModel):
    valid: bool = Field(description="宿主查看实际切图验收图后，是否确认十个主体全部合格")
    failure_kind: Literal["", "count", "completeness", "text", "watermark", "style"] = Field(
        description="合格填空字符串；失败分别对应数量、完整性、文字、水印、画风或词义问题")
    issue: str = Field(description="合格填空字符串；失败说明问题位置和内容")
    subject_count: int = Field(ge=0, description="实际看到的主体数量")


class PublishMetadata(BaseModel):
    tags: list[str] = Field(description="发布标签")
    short_title: str = Field(description="发布短标题")


class VoiceConfiguration(BaseModel):
    en: str = Field(description="英语配音音色")
    zh: str = Field(description="中文配音音色")
    ko: str = Field(description="韩语配音音色")


class ProductionConfiguration(BaseModel):
    learning_modes: list[LearningMode] = Field(description="默认生产的语言方向")
    voices: VoiceConfiguration = Field(description="各语言配音音色")
    language_pause: float = Field(description="两种语言之间的停顿秒数")
    word_pause: float = Field(description="相邻单词之间的停顿秒数")
    video_formats: list[VideoFormat] = Field(description="生产的视频版本")
    subject_generation_max_attempts: int = Field(description="主体图最多修正次数")
    publish_targets: list[str] = Field(description="自动化计划使用的目标平台")
    publish_config: dict[LearningMode, PublishMetadata] = Field(description="各语言方向的标题和标签配置")


class ProductionOutput(BaseModel):
    id: int = Field(description="成片数据库记录标识")
    production_id: str = Field(description="成片的幂等业务标识")
    run_id: str = Field(description="日期对应的生产批次")
    publish_date: str = Field(description="北京时间计划发布日期")
    business_line: str = Field(description="业务线标识")
    content_kind: str = Field(description="语言方向及视频版本，如en-zh或en-ko-quiz")
    content_part: int = Field(description="成片分段序号")
    title: str = Field(description="成片标题")
    hashtags: str = Field(description="空格分隔的发布标签")
    source: str = Field(description="生产来源，如local_mcp或github_workflow")
    local_path: str | None = Field(description="本地视频路径")
    r2_url: str | None = Field(description="成片远端下载地址")
    r2_expires_at: str | None = Field(description="远端地址的过期时间")
    created_at: str = Field(description="记录创建时间")
    updated_at: str = Field(description="记录更新时间")


class PendingOutput(BaseModel):
    learning_mode: LearningMode = Field(description="待生产的语言方向")
    video_format: VideoFormat = Field(description="待生产的视频版本")
    content_part: int = Field(description="待生产的分段序号")


class ProductionPlan(BaseModel):
    publish_date: str = Field(description="北京时间计划发布日期")
    should_generate: bool = Field(description="是否存在待生产的成片")
    pending_outputs: list[PendingOutput] = Field(description="待生产的语言方向和版本")
    completed_outputs: list[ProductionOutput] = Field(description="已由GitHub交付的成片记录")
    desired_output_count: int = Field(description="计划交付的成片数量")
    should_resume_publish: bool = Field(description="是否已有成片并需要继续发布")
    existing_run_id: str = Field(description="已有远端成片的生产批次")
    pending_targets: list[str] = Field(description="待发布的平台")
    publish_targets: list[str] = Field(description="本计划的全部发布平台")
    skip_reason: str = Field(description="无需生成时的原因")


class LanguageLearningContext(BaseModel):
    production_config: ProductionConfiguration = Field(description="统一生产参数")
    recent_topics: list[str] = Field(description="近期已使用的主题")
    pack_topics: list[str] = Field(description="已入库的全部词包主题")
    deduplication_days: int = Field(description="主题去重统计天数")
    recent_words: list[str] = Field(description="近期已使用的英语词汇")
    word_history_days: int = Field(description="词汇历史统计天数")
    minimum_new_words: int = Field(description="每包十个词中至少需要的新词数量")
    production_plan: ProductionPlan | None = Field(description="传入publish_date时返回该日期的生产计划")
    production_outputs: list[ProductionOutput] = Field(description="传入publish_date时返回该日期的全部成片记录")


class PackPreparationResult(BaseModel):
    pack_id: str = Field(description="本次新建的词包标识")
    topic: str = Field(description="本次英文主题")
    learning_modes: list[LearningMode] = Field(description="词包包含的语言方向")
    vocabulary_prompt: VocabularyPrompt = Field(description="宿主生成双语词表所需的提示词与词库")
    next_tool: str = Field(description="词表生成后调用的校验工具")


class PackWordsResult(BaseModel):
    pack_id: str = Field(description="本次词包标识")
    topic: str = Field(description="本次英文主题")
    words: BilingualVocabulary = Field(description="已校验的中英与韩英词表，提交词包时原样传入")
    word_count: int = Field(description="不同英语词汇的数量")
    subject_sheet_prompt: str = Field(description="生成透明主体图的提示词")
    visual_validation_prompt: PromptInstructions = Field(description="宿主定位十个主体框的提示词")
    next_tool: str = Field(description="主体图生成并定位后调用的工具")


class SubjectCropCell(BaseModel):
    index: int = Field(description="主体顺序，从1开始")
    valid: bool = Field(description="该主体的切图是否通过代码校验")
    bbox: list[int] | None = Field(description="原图中主体的像素边界[左,上,右,下]")
    foreground_ratio: float = Field(description="主体前景像素占整张主题图的比例")
    issues: list[str] = Field(description="本主体的切图问题")


class PackSubjectSheetResult(BaseModel):
    valid: bool = Field(description="十张透明切图是否通过代码校验")
    issues: list[str] = Field(description="需要修正的定位或切图问题")
    cells: list[SubjectCropCell] = Field(description="各主体的切图检查结果")
    cutout_review_sheet_path: str = Field(description="宿主查看的十张切图整体验收图路径")
    cutout_paths: list[str] = Field(description="按词表顺序排列的透明主体切图路径")
    review_prompt: PromptInstructions = Field(description="宿主验收实际切图的提示词")
    next_tool: str = Field(description="验收后提交词包，或重新定位裁切的工具")


class SheetReviewResult(BaseModel):
    approved: bool = Field(description="宿主验收是否通过")
    review: SubjectSheetReview = Field(description="已记录的宿主验收结论")
    action: Literal["relocalize", "regenerate"] | None = Field(default=None, description="失败后的修正动作")
    failed_rounds: int = Field(default=0, description="当前主体图累计验收失败次数")
    validation_issues: list[str] = Field(default_factory=list, description="本次验收发现的问题")
    correction_instruction: str = Field(default="", description="下一次修正的具体要求")


class LanguageLearningPack(BaseModel):
    pack_id: str = Field(description="已保存的词包标识")
    topic: str = Field(description="词包主题")
    words: BilingualVocabulary = Field(description="中英与韩英词表")
    image_urls: list[str] = Field(description="十张透明主体图的远端地址，顺序与词表一致")
    status: str = Field(description="词包状态：ready可用、reserved已预留、used已使用")
    run_id: str | None = Field(description="领取词包的生产批次")
    publish_date: str | None = Field(description="领取词包的计划发布日期")
    claimed_at: str | None = Field(description="词包领取时间")
    created_at: str = Field(description="词包创建时间")
    updated_at: str = Field(description="词包更新时间")


class PackCommitResult(BaseModel):
    status: Literal["committed", "needs_revision"] = Field(description="词包已入库，或需要修正主体图")
    review: SheetReviewResult = Field(description="本次实际切图的验收结果")
    pack: LanguageLearningPack | None = Field(description="验收通过并保存后的词包记录")
    next_tool: str = Field(description="建议的下一步工具")


class PackReleaseResult(BaseModel):
    released_pack_ids: list[str] = Field(description="本次归还的词包标识列表")


class TaskSubmission(BaseModel):
    skipped: bool = Field(default=False, description="该日期是否已完成生产而跳过启动")
    reason: str = Field(default="", description="跳过生产的原因")
    task_id: str | None = Field(default=None, description="已启动或复用的后台任务标识")
    task_path: str | None = Field(default=None, description="用于poll_task查询的任务文件路径")
    status: Literal["running"] | None = Field(default=None, description="后台任务初始状态")
    step: str | None = Field(default=None, description="后台任务执行步骤")
    run_id: str | None = Field(default=None, description="生产批次或预览批次")
    reused: bool = Field(default=False, description="是否复用了同一步骤正在运行的任务")
    poll_tool: str = Field(default="language_learning_poll_task", description="查询任务进度和结果的工具")


class VideoPart(BaseModel):
    part: int = Field(description="视频分段序号")
    output_path: str = Field(description="本地视频文件路径")
    title: str = Field(description="视频标题")
    word_start: int = Field(description="本段首个单词的序号")
    word_end: int = Field(description="本段末个单词的序号")
    duration: float = Field(description="本段视频时长，单位秒")


class VideoResult(BaseModel):
    learning_mode: LearningMode = Field(description="视频语言方向")
    video_format: VideoFormat = Field(description="视频版本")
    output_paths: list[str] = Field(description="本地成片路径列表")
    video_parts: list[VideoPart] = Field(description="各分段标题、路径和时长")
    duration: float = Field(description="视频总时长，单位秒")
    word_count: int = Field(description="视频包含的单词数量")


class LanguageTaskResult(BaseModel):
    run_id: str = Field(description="成片所属的生产批次")
    topic: str = Field(description="本次词包主题")
    pack_id: str | None = Field(description="预览使用的原词包标识")
    preview_only: bool = Field(description="是否为待验收的本地预览")
    words: list[VocabularyWord] = Field(description="预览使用的词表")
    videos: list[VideoResult] = Field(description="本地成片或预览信息")
    production_outputs: list[ProductionOutput] = Field(description="本次正式交付登记的成片记录")
    manifest_path: str | None = Field(description="本地交付清单路径")
    manifest_url: str | None = Field(description="远端交付清单地址")


class TaskError(BaseModel):
    message: str = Field(description="任务失败原因")
    type: str = Field(description="错误类型")
    details: dict[str, JsonValue] | None = Field(default=None, description="业务错误附加信息")


class TaskStatusResult(BaseModel):
    task_id: str = Field(description="后台任务标识")
    task_path: str = Field(description="本次查询的任务文件路径")
    run_id: str = Field(description="任务对应的生产或预览批次")
    step: str = Field(description="执行步骤")
    status: Literal["running", "succeeded", "failed"] = Field(description="执行中、已成功或已失败")
    done: bool = Field(description="任务是否已经结束")
    progress: str | None = Field(description="当前执行进度")
    created_at: str = Field(description="任务创建时间，UTC ISO 8601格式")
    updated_at: str = Field(description="任务更新时间，UTC ISO 8601格式")
    duration_seconds: float = Field(description="已执行的秒数")
    result: LanguageTaskResult | None = Field(description="成功任务的成片、词表与交付结果")
    error: TaskError | None = Field(description="失败任务的原因和业务信息")


class UploadedArtifact(BaseModel):
    kind: str = Field(description="文件类型，如video、manifest或delivery_manifest")
    url: str = Field(description="上传后的下载地址")
    key: str = Field(description="远端存储对象键")
    source_name: str | None = Field(default=None, description="源文件名称")
    learning_mode: LearningMode | None = Field(default=None, description="视频所属的语言方向")
    video_format: VideoFormat | None = Field(default=None, description="视频所属的版本")


class PreviewDeliveryResult(BaseModel):
    manifest_path: str = Field(description="更新后的本地交付清单路径")
    manifest_url: str = Field(description="远端交付清单地址")
    subject_sheet_url: str | None = Field(description="随交付登记的主体图地址")
    uploaded: list[UploadedArtifact] = Field(description="已上传的成片和交付清单")
    production_outputs: list[ProductionOutput] = Field(description="本次交付登记的成片记录")
