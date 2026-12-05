---
name: distill-finance-author-style
description: 按作者主页和作品数量准备样本，提炼风格档案、分析报告和写作技能并保存。
---

# 蒸馏作者风格

工具调用、参数、返回字段和任务查询以 MCP 说明为准。

1. 使用抖音研究 MCP 的 `analysis_manage_authors` 确认作者已登记；没有时先添加作者主页。
2. 使用独立媒体分析 MCP 的 `analysis_prepare_author_style`，传作者主页 `profile_url` 和作品数量 `count`。等待任务返回完整样本、分析要求、模板和 `preparation_path`，确认作者与实际数量。
3. 阅读本次全部完整样本和蒸馏方法，对照不同题材、篇幅和时间，提炼稳定的开篇、结构、节奏、语言和收尾特点。
4. 生成分析报告、风格档案和可独立使用的写作技能；每项依据能追溯到具体案例和连续短原文，来源与本次样本一致。
5. 从原始发布标签提炼选择、组合和排序规律，不从正文补造标签，不把一个平台的规律直接当成其他平台证据。
6. 使用媒体分析 MCP 的 `analysis_save_author_style` 校验并保存结果；再使用抖音研究 MCP 的 `analysis_save_author_style_to_database`，将返回的作者主页、风格档案、报告、Skill 和样本清单保存到 Cloudflare D1。只有用户要求用于后续写作时才设为默认作者；作者原文与生成档案不写入 Git。

不声称读过未返回的样本，不把转写当作已校听稿。需要同时写稿时，按 `collect-finance-copy` 继续。
