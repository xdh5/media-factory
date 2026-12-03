# 📚 语言学习 MCP

让 Agent 帮你准备语言词包、整理配图，并提交视频制作任务。词包可以保存复用，不必每次从头准备。

## ✨ 能做什么

- **准备词包**：查询已有主题和词汇，校验新词表。
- **整理配图**：裁出透明主体图，查看实际切图后验收入库。
- **提交制作**：按日期和语言启动视频制作，查询进度并获取成片。

## 🚀 开始使用

先按[项目首页](../../README.md#快速开始)准备 Docker 镜像和环境配置，再将语言学习 MCP 接入你的 Agent 客户端：

```powershell
docker run --rm -i --env-file .env -v "${PWD}/data:/app/data" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.language_learning
```

## 💬 这样告诉 Agent

> 做一个水果主题的中文、韩语学习词包，配好图片并入库。

> 用已有词包，制作 2026 年 12 月 5 日的中文学习视频。

Agent 会按[词包技能](../../.agents/skills/produce-language-learning-pack/SKILL.md)或[视频技能](../../.agents/skills/produce-language-learning-video/SKILL.md)完成对应任务。

视频样式和制作说明见[语言学习工作流](../../workflows/language_learning/README.md)。
