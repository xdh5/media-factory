# 🎬 语言学习视频

把已准备好的词包制作成带配图和双语配音的学习短视频，默认支持中文、韩语。

## ✨ 两种视频

- **跟读版**：男声、女声交替朗读教学语言和目标词语。
- **问答版**：先看图听问题，倒计时结束后揭晓答案。

教学语言按参数配置；中文和韩语跟读版均为英语男声先读、目标语言女声跟读。韩语问答版由韩语男声问“이게 뭐예요?”，韩语女声回答。视频按实际词条数量和配音时长制作。

## 🚀 开始制作

接入[语言学习 MCP](../../mcp/language_learning/language_learning.md)后，告诉 Agent 想制作的日期和语言即可。没有合适的词包时，先让 Agent 准备词包。

同一天所选语言已有成片时会跳过制作。制作失败后会归还词包，下次重新开始。

## 🎨 换昵称和图标

打开[参数文件](parameters.py)，找到要修改的语言：`zh` 是中文，`ko` 是韩语。例如修改韩语卡片：

```python
"nickname": "你的昵称",
"icon_file": "my-icon.png",
```

将自己的图标保存为 `my-icon.png`，放进[静态素材目录](infrastructure/static/)。推荐使用透明背景 PNG，图片会自动缩放到原来的图标位置。昵称留空即可隐藏，位置和大小可以沿用原配置。

同一处也能换背景。使用图片时，将文件放进静态素材目录，修改 `background_file`；使用纯色时这样填写：

```python
"background_file": None,
"background_color": "#EBD7BC",
```

## 🌍 添加其他语言

以“用中文学英语”为例，语言代码使用 `en`。

1. 打开[参数文件](parameters.py)，保留已有内容，在 `LANGUAGES` 中添加下面这项，注意与上一项之间加逗号：

   ```python
   "en": {
     "name": "英语",
     "english_name": "English",
     "voice": "en-US-AriaNeural",
     "teaching_language": "zh",
     "question_voice": "en-US-GuyNeural",
     "question_text": "What is this?"
   }
   ```

2. 打开[参数文件](parameters.py)，在 `CARD_VISUALS` 里复制一份 `ko` 的完整配置，把键名改成 `en`，再修改昵称、图标和背景。例如昵称填“我的英语课堂”，图标填 `english-icon.png`。其余位置和尺寸可直接沿用。

3. 把 `english-icon.png` 和国旗 `en.png` 放进[静态素材目录](infrastructure/static/)。国旗按语言代码找文件，因此这里必须叫 `en.png`；英语选用哪面旗帜由你决定。

4. 让 Agent 准备包含英语的词包，再告诉它“制作英语学习视频”。已有词包需要包含英语词表才能使用。

想让英语成为默认制作语言，在[参数文件](parameters.py)中修改：

```python
DEFAULT_TARGET_LANGUAGES = ("en",)
```

也可以保留多种语言，例如 `("zh", "ko", "en")`。

添加其他语言时，将上述 `en` 换成对应的小写语言代码，并选用该语言的女声音色。可用音色见[本地音色目录](infrastructure/static/edge_voices.json)，使用其中的 `voice_id`；如果目录没有该语言，需要先补充对应的 Edge TTS 音色记录。教学语言按参数配置；中文和韩语跟读版均为英语男声先读、目标语言女声跟读。韩语问答版由韩语男声问“이게 뭐예요?”，韩语女声回答。

修改配置或素材后，按[项目首页](../../README.md#快速开始)重新构建 Docker 镜像，并重启客户端中的语言 MCP 服务。

## 📦 获取成片

本地成片保存在仓库的 `cache/output/language_learning/`，任务完成后 Agent 会提供成片和远端交付地址。
