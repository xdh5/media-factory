---
name: produce-finance-video
description: 使用财经库定稿制作认知口播长视频及 YouTube Shorts，使用已登记的分镜图片完成整条生产。
---

# 制作财经视频

## 准备

- 确认北京时间计划日期，缺失或有歧义时询问。`finance_get_config` 读取生产配置，`finance_get_inventory` 查询库存与缺片。
- 正文、分镜、SSML、发布文案和三版封面均使用稿库定稿；缺项先按 `collect-finance-copy` 补齐。生产不现场改稿、重做封面或代码叠字。
- 启动前用 `finance_manage_storyboard_images(aweme_id)` 领取分镜图片任务。宿主读取参考图和指令，逐镜生成后按顺序提交 `image_paths`，上传 R2 并登记。全部分镜图片必须与当前定稿版本一致。
- 分镜及封面固定使用参考图中的唐僧主角，背景为唐代取经年代的生活场景；人物长相与服饰跨镜、跨篇保持一致，动作和场景随内容变化。
- 正文每个非空行均生成分镜图片，配音和画面覆盖完整正文。MCP 和工作流不调用生图模型。

## 完整生产

每天默认制作一篇，调用 `finance_start_production(publish_date, content_part=1)`。保存返回的 `workflow_id`，用 `finance_get_task(workflow_id=...)` 跟进。

工作流自动读取定稿、从 R2 下载分镜图片、准备配音与时间轴、制作图片运镜与字幕、合成长短视频、上传 R2 并登记产物。启动后持续运行，不需要宿主调用续跑工具。

只有 `stage=completed` 才代表整条流程完成。失败时核实错误，缺图先生成并登记，再按原日期和分片重新启动；运行中的任务会复用。生产不搜索或下载实拍视频。

## 交付与核对

- 长视频从第一幕开始，不插入封面。三版封面独立交付：`cover.png`（4:3）、`cover-portrait.png`（3:4）、`cover-widescreen.png`（16:9）。
- `youtube-short.mp4` 按定稿选段截取长片画面和原声，约500字，1080×1920；保留字幕、贴图与运镜，横画面居中，上下为同镜头模糊压暗背景。顶部全程显示完整标题，按 `title_lines` 分一至两行，首行白、次行黄，显示时仅保留顿号；不另做封面、配音或静音首帧，不增加时长拦截。
- `youtube-description.txt` 使用定稿说明和10个专用标签，不生成章节。
- 核对长短片尺寸、实际时长、字幕和最后一镜完整性，交付本地成片、清单、标题标签及 R2 地址。

仅在维护配音与分镜资源、排查渲染或资源清理时，阅读 [资源维护](references/resource-maintenance.md)。
