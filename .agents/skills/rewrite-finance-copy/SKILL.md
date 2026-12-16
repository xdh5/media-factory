---
name: rewrite-finance-copy
description: 财经原稿整理。用户要求整理已有口播稿、清理广告和引流内容、保留原文或处理库存独白稿时使用。需要按主题原创时使用 write-finance-copy。
---

# 财经原稿整理

## 选择原稿

先调用 `finance_get_config` 读取生产配置，再阅读[口播稿整理要求](../../../mcp/finance/prompts/editorial-rewrite.md)。

优先使用用户指定的可用原稿。需要从库存选稿时，调用 `finance_manage_drafts(action="list", missing_only=true)`，读取未使用稿件的 `transcript_corrected`，保留对应的 `aweme_id`。已有待分镜正文时直接沿用定稿。按北京时间核对近 14 天实际发布记录，排除重复选题。

只处理可直接使用的单人独白。遇到访谈或多人对话，库存选稿时继续找下一篇。指定稿件不适用或没有可用原稿时说明原因，不自行换题或转为原创。

## 整理与交付

按整理提示词清理推广内容，保留原稿的措辞、人物、事实归属和自然段。核对正文是否遗漏有效内容或残留推广。无需检索热点、读取作者风格或执行原创顺稿检查。

只要稿件时交付正文。需要完整预制时，按[定稿与配图](../../../mcp/finance/prompts/editorial-finalize.md)执行。标签根据正文生成。

已有来源的稿件使用 `finance_manage_drafts(action="save", records=[{"aweme_id": 原标识, "editorial": 完整定稿}])` 保存。`db_source_hook` 取原稿中的连续原文，`source_hook` 取清理后的正文开头。没有对应来源记录时，交付已完成的内容并说明无法按原稿入库，不虚构标识或以原创稿入库。
