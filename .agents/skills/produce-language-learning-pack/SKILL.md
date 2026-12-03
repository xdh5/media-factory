---
name: produce-language-learning-pack
description: 按目标语言制作可复用词包与十张透明主体图，默认制作中文和韩语词表。
---

# 制作语言学习图包


## 选择主题

默认 `target_languages=["zh", "ko"]`，其他语言先在 `workflows/language_learning/parameters.py` 配置名称和音色，再使用对应代码。教学语言按参数配置；中文和韩语跟读版均为英语男声先读、目标语言女声跟读。韩语问答版由韩语男声问“이게 뭐예요?”，韩语女声回答。给 `language_learning_get_pack_deduplication` 传入相同语言列表，查 `pack_topics` 和近期词库。用一个英文单词选题，避开库内和本批重复。批量覆盖名词、动词和形容词。图包无需发布日期。

## 生成词表

读取 `mcp/language_learning/prompts/vocabulary-user.md`，结合去重查询返回的近期词库与规则生成所选语言的 JSON 词表。将 `topic`、`target_languages` 和完整 JSON `response_text` 交给 `language_learning_validate_pack_words` 校验。通过后取得 `pack_id`，后续裁图和入库沿用同一标识。每包入库后刷新词库再选下一包。

## 生图和裁切

按 `subject_sheet_prompt` 生成真实 Alpha 透明 PNG，再按同一回执的 `visual_validation_prompt` 定位十个主体。用 `language_learning_crop_pack_subjects` 切图，按返回的 `review_prompt` 查看实际验收图。缺边或串格先重新定位，内容错误才重生。允许彩色杂边。

先定位主体边界，再对切图做内容验收。透明通道由工具检查，宿主只审核实际可见的内容。

## 验收入库

用 `language_learning_commit_pack` 提交 `pack_id`、主体图路径和 `review` 验收结论，入库直接读取该标识对应的已校验主题和词表。`status=committed` 表示已入库，`needs_revision` 时按修正要求处理后重新裁切和验收。提交结果不明先给 `language_learning_get_pack_deduplication` 传相同语言列表查入库主题。主题修正三次仍失败就换题。服务错误重试一次仍失败时报告原因和完成数。
