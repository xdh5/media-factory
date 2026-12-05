# 📚 语言学习

做词包、配图片，再把它们做成语言学习视频。词包存好后，下次可以继续用。

## 有哪些工具

| 方法 | 用来干什么 |
| --- | --- |
| `language_learning_get_pack_deduplication` | 看哪些主题和单词已经用过，准备新词包时少重复 |
| `language_learning_validate_pack_words` | 检查新词表有没有缺项、语言对不对、重复词是不是太多 |
| `language_learning_crop_pack_subjects` | 从拼好的图片里裁出每个单词对应的透明图片 |
| `language_learning_commit_pack` | 确认图片没问题后，把词表和图片一起存成词包 |
| `language_learning_get_production_plan` | 看指定日期和语言有没有做好的视频 |
| `language_learning_start_production` | 选日期和要学的语言，开始制作视频 |
| `language_learning_poll_task` | 看视频做到哪一步了，完成后拿到成片地址 |

## 怎么用

> 做一个水果主题的中文、韩语词包，配好图片存起来。

> 用已有词包，制作12月6日的韩语学习视频。

> 看看刚才的视频做好没有。

换语言、背景、图标和昵称的方法见[视频制作说明](../../workflows/language_learning/README.md)。

## 接入

先按[项目首页](../../README.md#快速开始)准备 Docker 和配置，再在 MCP 客户端添加以下启动命令：

```powershell
docker run --rm -i --env-file .env -v "${PWD}/integrations/media-analysis:/app/integrations/media-analysis" -v "${PWD}/cache:/app/cache" media-factory python -m media_factory_mcp.language_learning
```
