---
name: write-finance-author-style
description: 用户明确要求write独立写作或按已蒸馏作者风格撰写认知文章、口播稿时，读取指定或默认风格档案与写作Skill完成正文。
---

# 按作者档案写作

使用collect-finance-copy核对受众、正文与定稿要求；本技能用于明确的write，不替代默认rewrite。

调用finance_manage_author_styles(action="write",author=用户指定作者)。未指定作者时省略author，使用数据库当前默认档案。读取返回的完整writing_skill、style_profile、instructions和metadata_instructions；本地引用路径不可访问时直接使用返回的档案对象，不要求MCP连接通用模型。

先核对本次主题和素材，再按档案的标题、开篇、结构、节奏、语言和收尾规则组织新稿。档案是写作方法，样本经历、事实、独有句段和作者署名不能移植成新稿内容；项目受众和本次明确要求优先。

没有已保存档案时先按distill-finance-author-style建立，不假装已经学习作者。正文完成后按collect-finance-copy生成其余定稿字段并保存，标签定稿复用同一作者的tag_craft及写作Skill中的标签规则，不另选作者；只有用户要求制作或发布时继续对应流程。
