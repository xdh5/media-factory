---
name: analyze-finance-douyin
description: 复盘财经抖音账号时，读取公开作品的原始指标和 Cloudflare D1 定稿。
---

# 复盘财经抖音

工具调用、参数、返回字段和任务查询以 MCP 说明为准。

通过抖音研究 MCP 读取当前抖音账号的公开作品和平台原始指标。使用项目创作者授权，不读取 Publisher 会话；授权失效时提示更新。

按用户的问题分析。需要核对作品对应的发布记录时，使用抖音研究 MCP 的 `analysis_match_douyin_publications`；只依据返回的记录分析，不读取其他业务稿件，也不打开、下载、播放或转写视频。缺失数据如实说明。
