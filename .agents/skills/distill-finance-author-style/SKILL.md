---
name: distill-finance-author-style
description: 从财经完整案例库中选择作者，提炼可追溯的风格档案、分析报告和写作Skill，或按新样本更新档案。
---

# 蒸馏案例作者风格

先用finance_list_writing_case_authors查看案例库的作者、主页和样本数；昵称不唯一时确认主页，不把相似昵称视为同一人。

调用finance_prepare_author_style(author=主页或唯一昵称)，读取返回的全部完整样本和分析指令。通过finance_get_style_alchemy_reference按需读取analysis-framework、style-profile-schema和writing-skill-template，依照通用五维及口播场景拆解。题材、长短、时间存在差异时对照稳定特征；不声称读过工具未返回的文章，不把转写文字当作已校听稿。

由宿主生成分析报告、结构化style_profile和可独立加载的writing_skill。维度依据须能定位到case_id和连续短原文，source_manifest与准备结果一致；写作Skill读取自身references/style_profile.yaml。另根据tag_samples蒸馏tag_craft，记录原始标签的数量、频次、组合、排序和有序来源依据；缺失时不从正文补造，不将一种平台的样本当作另一平台的直接证据。

通过finance_manage_author_styles(action="save",...)保存并回读。作者原文、身份和生成档案不写入Git；生成Skill由工具导出到data/finance/author-styles。用户要求将该作者用于后续write时保存make_default=true；只分析作者时不改默认值。

如用户同时要求写稿，保存后按write-finance-author-style继续；默认rewrite仍使用collect-finance-copy的原稿整理流程。
