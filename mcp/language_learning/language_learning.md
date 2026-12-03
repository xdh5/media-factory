# 📚 语言学习 MCP

制作中英、韩英双语词包，使用库存词包生成原版和倒计时问答版视频。

启动入口：`python -m media_factory_mcp.language_learning`。

## 🧰 工具

下列工具统一带 `language_learning_` 前缀，参数和返回字段通过 MCP 的结构化 Schema 提供。

| 工具 | 用途 |
| --- | --- |
| `get_context` | 查询配置、库存主题和近期词库；按日期查询计划与全部成片 |
| `prepare_pack` | 准备英文主题，获取双语词表提示词与词包标识 |
| `validate_pack_words` | 校验双语词表，获取主体图生成与定位提示词 |
| `validate_pack_subject_sheet` | 按十个主体框裁切，返回实际验收图与验收提示词 |
| `commit_pack` | 提交验收结论，合格后上传主体图并将词包入库 |
| `release_pack` | 归还失败或中断任务预留的词包 |
| `start_production` | 启动指定日期的视频生产与交付 |
| `poll_task` | 查询任务进度、成片、交付地址或错误原因 |
| `start_existing_preview` | 使用原词包制作一个语言方向和版本的本地预览 |
| `deliver_existing_preview` | 交付已验收预览并更新该版本成片记录 |

## 🎨 制作词包

调用 `get_context` 查看已有主题和近期词库，选择一个英文类别词，再用 `prepare_pack` 获取词表提示词。每包包含同一组十个概念的中英与韩英词表，至少五个英语词在最近一百天未使用。

将宿主生成的词表交给 `validate_pack_words`，按回执中的 `subject_sheet_prompt` 生成透明 PNG，并按 `visual_validation_prompt` 确定十个主体框。定位框使用0～1000整数相对坐标，顺序为上排左到右、下排左到右，每框填写左、上、右、下。

调用 `validate_pack_subject_sheet` 取得十张切图和整体验收图，宿主按 `review_prompt` 查看实际图像，再通过 `commit_pack` 提交 `review`、词表和主体图路径。`status=committed` 表示入库完成；`needs_revision` 返回修正动作与问题，修正后重新裁切和验收。

## 🎬 制作视频

确认北京时间计划发布日期，调用 `get_context(publish_date)` 查看该日期的计划和成片，再调用 `start_production`。通过 `poll_task` 持续查询返回的同一 `task_path`，任务完成后交付成片路径与远端清单地址。

已有日期需要重做效果时，使用 `start_existing_preview` 选择语言方向 `en-zh` 或 `en-ko`、视频版本 `standard` 或 `quiz`、语音服务 `edge` 或 `azure`。宿主验收后，通过 `deliver_existing_preview` 完成正式交付。

## 📁 工作目录

| 内容 | 目录 |
| --- | --- |
| 生产缓存与任务 | `cache/language_learning/run-YYYYMMDD/` |
| 词包切图与验收图 | `cache/language_learning/packs/{pack_id}/subject-cutouts/` |
| 本地成片 | `cache/output/language_learning/run-YYYYMMDD/` |

词包与成片记录保存在 Cloudflare D1，主体图和远端成片保存在 R2。技能入口为 `produce-language-learning-pack` 和 `produce-language-learning-video`。
