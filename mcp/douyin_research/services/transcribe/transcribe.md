# 语音转文字

底层实现在 `mcp/douyin_research/services/transcribe`，工作流复用公开方法 `transcribe`。只调用 Groq Whisper 做语音识别，不调用文本大模型。抖音研究 MCP 的独立转写工具提供后台转写、宿主错别字与标点校对、校对文字保存；共享识别服务本身只返回原文。

## 用法

`transcribe(media_path, language="zh")`：把**本地**音视频转成文字。分享链接请先调用 `media_factory_mcp.douyin_research.services.download_video.download`，再用返回的 `video_path`。返回 `text` 和 `raw_text`，两者都是识别原文。

## 配置

`.env` 需要 `GROQ_API_KEY`。
