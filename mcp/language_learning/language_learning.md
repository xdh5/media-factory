# 📚 语言学习 MCP

按目标语言制作词包、原版和倒计时问答版视频。中文用英文教学，外语用中文教学。

启动入口：`python -m media_factory_mcp.language_learning`。

## 🧰 工具

下列工具统一带 `language_learning_` 前缀，参数和返回字段通过 MCP 的结构化 Schema 提供。

| 工具 | 用途 |
| --- | --- |
| `get_pack_deduplication` | 必传 `target_languages`，查询对应语言主题、近期词汇和去重规则 |
| `get_production_plan` | 必传日期；可传 `target_languages`，默认读取工作流参数，查询对应语言的成片缺项 |
| `validate_pack_words` | 校验所选语言 JSON 词表，通过后生成词包标识并返回主体图生成与定位提示词 |
| `crop_pack_subjects` | 按十个主体框裁切，返回实际验收图与验收提示词 |
| `commit_pack` | 提交验收结论，合格后上传主体图并将词包入库 |
| `start_production` | 按日期和目标语言启动视频生产与交付 |
| `poll_task` | 查询任务进度、成片、交付地址或错误原因 |

## 🎨 制作词包

调用 `get_pack_deduplication(target_languages)` 查看已有主题、近期词库与去重规则，选择一个英文类别词。宿主按[词表提示词](prompts/vocabulary-user.md)生成同一组十个概念的所选语言词表。

将 `topic`、`target_languages` 和宿主生成的 JSON `response_text` 交给 `validate_pack_words`，校验通过后取得 `pack_id`，后续裁图与入库沿用这个标识。按回执中的 `subject_sheet_prompt` 生成透明 PNG，并按 `visual_validation_prompt` 确定十个主体框。定位框使用0～1000整数相对坐标，顺序为上排左到右、下排左到右，每框填写左、上、右、下。

调用 `crop_pack_subjects` 取得十张切图和整体验收图，宿主按 `review_prompt` 查看实际图像，再通过 `commit_pack` 提交 `pack_id`、主体图路径和 `review`；入库直接读取该标识保存的已校验主题与词表。`status=committed` 表示入库完成；`needs_revision` 返回修正动作与问题，修正后重新裁切和验收。

## 🎬 制作视频

`target_languages` 使用小写 ISO 代码，例如 `["zh", "ko"]` 制作中文和韩语，`["zh"]` 只做中文，`["ko"]` 只做韩语。中文自动用英文教学，外语自动用中文教学，卡片、配音和标题使用同一规则。

视频配音按每种目标语言分别配置教学语言男声和目标语言女声；原版交替读词，问答版由男声提问、女声读目标词。

调用 `start_production(publish_date, target_languages)` 启动生产。`target_languages` 可省略，默认读取工作流参数；视频版本也在工作流参数中配置。通过 `poll_task` 查询同一 `task_path`，需要查看完成情况时调用 `get_production_plan` 并传相同日期和语言列表。生产失败或取消时自动归还未使用词包。

默认目标语言为中文和韩语，可在 MCP 调用或 GitHub Actions 参数中覆盖。新增语言时，在 `workflows/language_learning/config/languages.json` 添加语言代码、中文名称 `name`、英文名称 `english_name` 和音色 `voice`。Docker 提供 Noto 字体，卡片和倒计时文字按语言自动匹配，无需单独放字体文件。宿主负责提供准确词表。词包必须覆盖本次所选语言；同一日期绑定的词包保持不变。


## 📁 工作目录

| 内容 | 目录 |
| --- | --- |
| 生产缓存与任务 | `cache/language_learning/run-YYYYMMDD/` |
| 已校验词表 | `cache/language_learning/packs/{pack_id}/validated-vocabulary.json` |
| 词包切图与验收图 | `cache/language_learning/packs/{pack_id}/subject-cutouts/` |
| 本地成片 | `cache/output/language_learning/run-YYYYMMDD/` |

词包与成片记录保存在 Cloudflare D1，主体图和远端成片保存在 R2。技能入口为 `produce-language-learning-pack` 和 `produce-language-learning-video`。
