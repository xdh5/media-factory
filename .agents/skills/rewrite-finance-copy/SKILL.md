---
name: rewrite-finance-copy
description: 财经原稿整理。从作者库各账号的最新抖音作品中去重选稿，或整理用户指定的原稿。清理广告和引流内容，保留原文。
---

# 财经原稿整理

## 选择原稿

先调用 `finance_get_config` 读取生产配置，再阅读[口播稿整理要求](../../../mcp/finance/prompts/editorial-rewrite.md)。

用户直接指定原稿时沿用原稿。自动选稿只从抖音研究 MCP 的 D1 作者名单获取最新作品，不从财经稿件库存选稿，不按默认风格作者筛选。

无论指定原稿还是自动选稿，宿主只根据语音转写文本和全文语境校对同音字、错别字、标点和断句。禁止查看、截帧识别或提取原视频字幕辅助校对。无法确定的词保留转写原文。配音和字幕共用同一份校对清理后的正文。

自动选稿只选正能量的作品，不选消极抱怨的作品。

1. 调用 `analysis_list_rewrite_sources`。工具实时读取每位作者最近的视频，按发布时间从新到旧合并，排除重复作品 ID 和已登记作品。检查 `author_count` 和 `failures`，单独说明未能读取的账号。候选不足时扩大 `per_author`，跳过本轮已排除的作品。
2. 用发布 MCP 的 `publishing_list_publications(business_line="finance")` 核对北京时间近 14 天各平台实际发布的作品，排除相同作品和重复选题。对本轮跨账号重复发布、同稿换标题的候选只保留最新一条。根据内容判断，不能只比标题。
3. 从最新的合适候选开始，用媒体分析 MCP 的 `analysis_download_video(share_text=work_url)` 下载，再用 `analysis_transcribe_video(media_path=video_path)` 转写。每个任务用 `analysis_get_task` 跟进到完成。校对识别错误和标点，保留原始转写及校对全文。根据全文复核重复情况，排除访谈、问答和多人对话，再整理入选的单人独白。多篇选稿还要对照本轮已选全文。
4. 保留入选作品的候选对象、作者、作品链接、发布时间和去重依据，不混入口播正文。没有合适原稿时说明原因，不转为原创。

## 整理与交付

按整理提示词清理推广内容，保留原稿的措辞、人物、事实归属和自然段。核对正文是否遗漏有效内容或残留推广。

只要稿件时交付正文。完整预制交付以下内容。

1. 口播正文。按完整句意分行，每行最多 60 字，不改动台词。
2. 长标题 `title` 沿用抖音作品原标题（候选的 `title`，入库后的 `caption`），仅去掉末尾话题标签和首尾空白。保留原有措辞、标点，不限长，不改写。短标题 `short_title` 从原标题连续截取 6～16 字，不足 6 字时使用完整原标题。自动选稿时跳过没有可用标题的作品，用户指定稿件缺标题时说明缺项，不另拟标题。
3. [分镜搜索词与字幕分屏](../../../mcp/finance/prompts/editorial-storyboard.md)。每个非空行只填一组 2～5 个英文单词的 Pexels 搜索词，存入 `storyboard`。宿主按提示词直接分屏并保存到 `subtitle_pages`。字幕换屏时沿用同一镜头。不写画面描述，不生成分镜图。
4. [两张封面](../../../mcp/finance/prompts/rewrite-cover-image.md)。定稿保存后调用 `finance_manage_cover`，查看并使用任务返回的[写实摄影样图](../../../mcp/finance/resources/rewrite-cover-style-reference.png)。中上部用白色超大字展示短标题，下方用金黄色大字展示完整原标题。只生成、检查并提交 3:4 竖版（portrait）和 4:3 横版（landscape）。

5. 根据正文确定四个相关且互不重复的发布话题，保存到 `hashtags`，每个话题不带井号或空白。发布时在短标题后附上这四个带井号的话题，供抖音、快手和视频号使用。已有待发定稿缺话题时先补齐定稿。

不生成摘要、YouTube 文案和标签、短视频选段、头条号文章或微头条。预制在两张封面登记后结束。用户另行要求制作长视频时，用原作品编号调用 `finance_start_production`，工作流逐镜按搜索词下载 Pexels 实拍视频。用户要求暂不保存时只展示结果，不入库、不上传。

需要入库时，先用抖音研究 MCP 的 `analysis_save_rewrite_source` 提交入选的 `candidate`、`transcript_raw` 和 `transcript_corrected`。只登记入选作品。若返回 `duplicate_count` 非零，跳过重复作品，不覆盖旧稿。用户要求仅展示时不登记。

来源登记成功后或用户指定已有来源时，使用 `finance_manage_drafts(action="save", records=[{"aweme_id": 原标识, "editorial": 完整定稿}])` 保存，再登记封面。定稿填写 `source_kind="rewrite"`、`article`、`title`、`short_title`、`storyboard` 和两个来源字段。`db_source_hook` 取校对全文中的连续原文，`source_hook` 取清理后的正文开头。没有对应来源记录时不虚构标识或以原创稿入库。
