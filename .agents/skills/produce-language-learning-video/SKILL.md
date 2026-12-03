---
name: produce-language-learning-video
description: 按日期和目标语言制作词汇短视频，默认中文、韩语，包含原版和问答版。
---

# 制作语言学习视频


## 检查制作计划

确认北京时间 `publish_date` 和目标语言。默认 `target_languages=["zh", "ko"]`。其他目标语言须先在 `workflows/language_learning/parameters.py` 配置名称和音色，再传相应小写 ISO 代码。教学语言按参数配置；中文和韩语跟读版均为英语男声先读、目标语言女声跟读。韩语问答版由韩语男声问“이게 뭐예요?”，韩语女声回答。调用 `language_learning_get_production_plan` 检查是否已有成片。已有时整批跳过。

## 启动制作

没有成片时调用 `language_learning_start_production(publish_date, target_languages)`。公共工作流领取覆盖所选语言的已验收词包，制作全部配置版本，上传 R2 并登记。

## 交付结果

使用 `language_learning_poll_task` 查询同一 task_path，直至完成。按最终结果交付本地成片、标题、标签和 R2 地址。

## 处理库存和失败

库存不足时按 `produce-language-learning-pack` 技能准备词包，再启动该日期的生产。失败或取消时公共工作流归还词包。下次启动从头执行。

## 发布

原版与问答版共用标题。发布记录按产物区分版本。平台发布使用对应发布技能。
