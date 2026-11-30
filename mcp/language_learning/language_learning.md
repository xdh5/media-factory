# 语言学习 MCP

编排入口：`python -m media_factory_mcp.language_learning`。

固定生产、模型任务 Prompt、自动预检与发布时间参数以本 MCP 返回值为唯一标准；Agent 与 GitHub Runner 只在模型执行主体上不同。

language_learning_get_production_config
language_learning_get_automation_plan
language_learning_get_topic_generation_prompt / language_learning_validate_topic_response

成片流程见 `.agents/skills/produce-language-learning-video/SKILL.md`。预制图包见 `.agents/skills/produce-language-learning-pack/SKILL.md`。Prompt 模板在 `prompts/`。

## 工具编排

```
language_learning_get_topics
└─ topic_dedup.get_topic
└─ workflows.language_learning.infrastructure.packs.list_language_learning_pack_topics（所有已入库图包主题，返回 pack_topics）
└─ services.vocabulary.list_recent_words（最近 100 天）

language_learning_occupy_topic(topic, learning_modes, publish_date)
└─ 查重后创建 cache/output 目录，返回按计划发布日期生成的 run_id；暂不写 D1
└─ 重做 D1 已存在的同一期时可显式传 redo_existing_run=true；普通生产保持关闭

language_learning_build_vocabulary_prompt(topic, learning_modes)
└─ services.prompt_service.build_vocabulary_prompt
└─ services.vocabulary.list_recent_words
   └─ prompts/vocabulary-user.md

[Agent 按 user_prompt 写词表]

language_learning_parse_vocabulary_response(response_text, learning_modes, topic, run_id)
└─ services.prompt_service.parse_vocabulary_response
└─ services.vocabulary.validate_words
   └─ 格式校验后要求 10 个单词中至少 5 个不在最近 100 天词库；暂不写 D1

预制词包路径：
language_learning_prepare_pack / language_learning_validate_pack_words
└─ 先查询 D1 图包主题，忽略大小写和首尾空白，已有主题直接拒绝；查询失败不生成词表
└─ 复用同一套词表 Prompt、解析器和最近 100 天重复规则

[宿主 Agent 生成一张真实 Alpha 透明主题图，并按共用视觉 Prompt 提交十个主体框]

language_learning_validate_pack_subject_sheet
└─ 复用 services.subject_cutouts.validate_subject_sheet 完成定位和十张主体切图

language_learning_review_pack_subject_sheet
└─ 复用整图视觉验收；未通过时禁止提交词包

language_learning_commit_pack
└─ 只上传通过验收的十张透明主体切图并写入 D1

language_learning_claim_pack / language_learning_start_compose_pack_cards
└─ GitHub Action 领取十张已验收切图后直接拼卡，不再执行首次切图和视觉验收

宿主 Agent 直接生成透明主体图，将图片路径交给切图验收接口，不登记图片任务。

language_learning_get_visual_validation_prompt
└─ 返回宿主 Agent 只定位十个主体坐标所需的 Prompt

[宿主 Agent 按 Prompt 提交十个主体框，不做内容质检]

language_learning_validate_subject_sheet
└─ services.subject_cutouts.validate_subject_sheet
   └─ 硬校验真实 Alpha 透明通道；按十个框输出十张透明主体和一张切图整体验收图

[宿主 Agent 打开十张实际切图组成的整体验收图做一次性验收]
  └─ 先调用 language_learning_get_sheet_validation_prompt，检查数量、切图完整性、文字、水印、画风和透明边缘

language_learning_review_subject_sheet
└─ 缺少真实透明通道或切图验收失败时重做透明图，不允许纯色背景兜底
└─ 未全部通过时禁止拼卡

language_learning_compose_cards
└─ services.subject_cards.compose_fixed_cards  （同步）

language_learning_start_compose_cards
└─ media_factory_mcp._task_runner.submit_task

language_learning_create_videos / language_learning_start_create_videos
└─ 默认同时生成 standard 原版分段和 quiz 倒计时问答版
└─ 问答版倒计时音轨默认 tools/static/sfx/countdown.mp3
└─ services.videos.create_vocabulary_videos
└─ services.delivery.attach_publish_manifest

language_learning_start_upload_r2
└─ services.delivery.upload_publish_assets_to_r2
   └─ 上传成片、主题图与发布清单

平台发布不属于本 MCP；统一调用 `python -m media_factory_mcp.publishing`。

language_learning_poll_task(task_path)
└─ media_factory_mcp._task_runner.poll_task
```

已有日期需要验收重做效果时，调用 `language_learning_start_existing_preview(publish_date, learning_mode, video_format, tts_provider)`，再轮询返回的任务。预览只读取该日期绑定的原词包，沿用词序和主体图，在独立目录生成本地成片，不上传 R2、不登记产物、不发布。语音服务可明确选择 `edge` 或 `azure`。

确认重做片用于交付后，调用 `language_learning_deliver_existing_preview(task_path)`，上传该预览并更新正式产物。重做片使用包含任务标识的独立媒体地址，避免平台复用旧媒体及旧帖去重记录；其他版本的清单保持不变。不同语言的预览任务使用独立锁，可同时制作。

## 工程分层

| 文件 | 职责 |
| --- | --- |
| `__main__.py` | stdio 启动入口 |
| `server.py` | 创建 FastMCP 并注册 Tools |
| `tools/` | Tool 接口注册，不放业务实现 |
| `prompts/` | 词表、透明主题图、定位和切图验收 Prompt |
| `workflows/` | 共用查询、直接制作、预制包、成片交付和后台任务编排 |
| `services/prompt_service.py` | 词表与主题图 Prompt 生成、词表解析 |
| `services/vocabulary.py` | 最近 100 天词库、新词比例校验与历史记录 |
| `services/subject_cards.py` | 透明校验、定位切图、切图验收图和单词卡渲染 |
| `services/videos.py` | 卡片与双语 TTS 合成竖版成片 |
| `services/delivery.py` | 成片交付清单、产物登记和 R2 上传 |
| `errors/` | 领域错误与错误码 |
| `config/` | 服务说明、生产参数、路径和技术常量 |
| `infrastructure/` | D1、R2、生图和后台任务适配入口 |

## 目录

中英和韩英各交付一条包含十个词的原版和一条问答版。原版标题从当期词表抽词，问答版标题使用当期主题。MCP 和 GitHub Actions 共用出片与标题逻辑。

晨间补产只制作缺失成片。词包的临时锁定期限为七小时，四种成片全部上传 R2 并登记后才标记为已使用。失败或取消时释放临时锁，领取时也会回收过期锁。补产沿用已交付视频的 R2 地址，完成后再次检查产物是否齐全。

- 缓存：`cache/language_learning/{run_id}/`
- 预制词包验收缓存：`cache/language_learning/packs/{pack_id}/subject-cutouts/`
- 成片：`cache/output/language_learning/run-YYYYMMDD/`，日期为北京时间计划发布日期
- 产物记录：本地成片成功后写入 `source=local_mcp`；GitHub 在 R2 交付成功后写入 `source=github_workflow`；`language_learning_get_production_outputs(publish_date)` 可按日期查询
- 话题与单词历史：通过 `CLOUDFLARE_DATA_API_URL` 指向的鉴权 Worker 访问 Cloudflare D1
