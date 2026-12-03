---
name: produce-language-learning-pack
description: 制作可复用的语言学习预制图包，包含中英和韩英词表及十张透明主体图。
---

# 制作语言学习图包

1. 用 `language_learning_get_context` 查 `pack_topics` 和近期词库。用一个英文单词选题，避开库内和本批重复；批量覆盖名词、动词和形容词。图包无需发布日期。
2. 调用 `language_learning_prepare_pack`，按提示生成中英、韩英词表，再用 `language_learning_validate_pack_words` 校验。每包入库后刷新词库再选下一包。
3. 按 `subject_sheet_prompt` 生成真实 Alpha 透明 PNG，再按同一回执的 `visual_validation_prompt` 定位十个主体。用 `language_learning_validate_pack_subject_sheet` 切图，按返回的 `review_prompt` 查看实际验收图。缺边或串格先重新定位，内容错误才重生；允许彩色杂边。
   先定位主体边界，再对切图做内容验收；透明通道由工具检查，宿主只审核实际可见的内容。
4. 用 `language_learning_commit_pack` 一并提交词表、主体图路径和 `review` 验收结论；`status=committed` 表示已入库，`needs_revision` 时按修正要求处理后重新裁切和验收。提交结果不明先用 `language_learning_get_context` 查入库主题。主题修正三次仍失败就换题；服务错误重试一次仍失败时报告原因和完成数。
