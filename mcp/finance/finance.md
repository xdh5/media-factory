# 财经 MCP

提供原创定稿、作者风格和财经视频制作。作者管理、作品获取和热点查询使用[抖音研究 MCP](../douyin_research/README.md)。通过 `python -m media_factory_mcp.finance` 启动。

| 工具 | 职责 |
| --- | --- |
| finance_get_config | 生产配置 |
| finance_manage_drafts | 读取和保存未使用稿件 |
| finance_manage_cover | 三版封面任务和登记 |
| finance_manage_storyboard_images | 分镜生图任务和登记 |
| finance_start_production | 配音、合成与交付 |
| finance_get_task / finance_get_inventory | 任务进度与库存 |
| finance_start_douyin_analysis | 公开作品指标与定稿只读复盘 |
| finance_prepare_author_style | 本次提供样本的校验、来源指纹和蒸馏指令 |
| finance_get_style_alchemy_reference | 上游分析框架、档案规范和写作模板 |
| finance_manage_author_styles | 风格报告、档案、Skill及write上下文 |

工具在workflows按业务组合services及既有工作流；实际工具以注册清单为准。内部提示和校验函数保留为业务实现，不单独暴露。公共规则放在 config/server.py，具体交互见项目 collect-finance-copy 和 produce-finance-video 技能。

预制稿由宿主按技能筛选四平台共同热点，核对近14天实际发布记录，再按蒸馏作者档案原创写作并生成定稿字段。采集内容仅作为真实素材和风格样本，入库时统一校验。制作直接使用定稿，分镜、翻译、重点句和章节由宿主生成。MCP 不调用外部通用模型；语音合成与转写保留。GitHub Runner 在 MCP 外的既有模型调用独立保留。后台任务通过 finance_get_task 跟进至完成。



## 作者风格蒸馏

| 工具 | 职责 |
| --- | --- |
| finance_prepare_author_style | 按主页或唯一昵称准备完整样本、指纹及分析指令 |
| finance_get_style_alchemy_reference | 读取固定版本的分析框架、档案规范、写作模板 |
| finance_manage_author_styles | list/get/save/set_default/write：管理每位作者的报告、档案、Skill和默认选择 |

宿主提供当次完整样本，先核对作者并阅读全文，再按Style Alchemy五维分析、提交带原文依据的档案和完整写作Skill。保存时校验作者、案例ID、来源指纹与引用，记录存入D1；读取时导出到data/finance/author-styles。样本原文不另建库，作者身份和原文不进入Git。

写作前，action=write返回所选或默认风格的完整Skill、结构化档案和正文要求；按宿主Skill执行原创写作。通用模型由宿主提供，MCP不连接模型、读取模型密钥或执行模型回退。

方法来源：Style Alchemy（https://github.com/snowmays/style-alchemy），固定版本与MIT许可保存在prompts/style-alchemy。项目适配加入完整样本的短原文依据校验和口播规则，不把上游示例风格当作真实作者结论。

标签风格使用准备结果中的tag_samples：从原始发布文案提取有序话题，宿主归纳选择、组合和排序，保存为tag_craft。保存时核对原始字段及完整标签顺序，来源指纹包含标签原文。write同时返回metadata_instructions，配套标签沿用同一作者规则；缺少话题或跨平台迁移时明确证据范围。
