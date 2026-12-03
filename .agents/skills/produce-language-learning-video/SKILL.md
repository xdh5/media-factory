---
name: produce-language-learning-video
description: 按日期和目标语言制作词汇短视频，默认中文、韩语，包含原版和问答版。
---

# 制作语言学习视频

1. 确认北京时间 `publish_date` 和目标语言。默认 `target_languages=["zh", "ko"]`；其他目标语言须先在 `workflows/language_learning/config/languages.json` 配置名称和音色，再传相应小写 ISO 代码。中文使用英文教学，外语使用中文教学。需要查看计划时，给 `language_learning_get_production_plan` 传同样的日期和语言列表。
2. 调用 `language_learning_start_production(publish_date, target_languages)`。公共工作流领取覆盖所选语言的已验收词包，完成卡片、教学与目标语言配音、原版和问答版合成、R2 上传及登记。
3. 使用 `language_learning_poll_task` 查询同一 task_path，直至完成；按最终结果交付本地成片、标题、标签和 R2 地址。
4. 库存不足时按 `produce-language-learning-pack` 技能准备词包，再启动该日期的生产。失败或取消时由公共工作流自动归还未使用的预留词包。
5. 原版与问答版共用标题；发布记录按产物区分版本。平台发布使用对应发布技能。
