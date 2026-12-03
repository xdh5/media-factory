# 作者风格蒸馏

由宿主完成样本阅读、分析和写作Skill生成。MCP只准备完整样本、检查引用并保存结果，不调用通用模型。

先核对返回的作者标识和全部样本。以五个通用维度分析标题、开篇、结构节奏、语言、结尾，按需用口播场景扩展；具体方法、档案字段和Skill模板分别通过 finance_get_style_alchemy_reference 读取。

区分跨篇稳定特征、主题相关变化及偶然写法。覆盖多个主题、长短与不同时间的样本；逐篇阅读全文，不能仅根据标题生成作者画像。只有14篇就写14篇，不把推荐样本量冒充实际阅读数；转写未逐条校听时保留该状态，不把ASR断行当作原作者标点习惯。

输出三份产物：

1. analysis_report：中文分析报告，说明样本范围、各维度规则、短原文依据、反例与不确定性。样本来源不作为新稿事实依据。
2. style_profile：按上游Schema组织的结构化对象，包含五维规则、portrait、forbidden、tunables和口播scene_extras。profile_id、sample_count采用准备结果；source_manifest原样携带sample_manifest。增加evidence数组，每项包含dimension、case_id、quote、rule；quote必须是完整样本中的连续短原文，每个维度至少来自两篇不同案例。
3. writing_skill：完整中文SKILL.md，frontmatter的name为write-as-{profile_id}；description说明按该档案写作的场景。正文先读取references/style_profile.yaml，再把五维结论转成具体写作动作，区分必守规则、可选手法和禁区。不机械堆砌口头禅，不将主题偏好冒充通用风格，不复制样本句段或冒充原作者经历。与项目受众和本次事实材料兼容。

用finance_manage_author_styles(action="save",author=作者标识,case_ids=实际阅读ID,style_profile=档案对象,analysis_report=报告,writing_skill=技能正文)提交。只有用户指定当前write默认风格时才设置make_default=true。保存后通过get和write回读，确认数据库记录与导出文件一致。

全部来源和作者身份只保存在数据层及本地导出，公开仓库只维护通用方法和上游许可。
