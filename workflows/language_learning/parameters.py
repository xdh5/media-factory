"""语言学习工作流的用户参数。"""

# 默认制作的目标语言；每次提交任务时也可指定语言。
DEFAULT_TARGET_LANGUAGES = ("zh", "ko")

# 制作的卡片版本：standard 为跟读版，quiz 为倒计时问答版。
VIDEO_FORMATS = ("standard", "quiz")

# 目标语言名称与女声音色；新增语言时添加一项。
# name 为中文名称，english_name 为英文名称，voice 为本地音色目录中的 voice_id。
LANGUAGES = {
    "zh": {
        # 目标语言的中文名称。
        "name": '中文',
        # 目标语言的英文名称。
        "english_name": 'Chinese',
        # 目标语言女声的 Edge TTS 音色标识。
        "voice": 'zh-CN-XiaoxiaoNeural',
        # 跟读版男声朗读使用的语言。
        "teaching_language": "en",
        # 问答版的男声提问与完整问题。
        "question_voice": "en-US-GuyNeural",
        "question_text": "What is this?",
    },
    "ko": {
        # 目标语言的中文名称。
        "name": '韩语',
        # 目标语言的英文名称。
        "english_name": 'Korean',
        # 目标语言女声的 Edge TTS 音色标识。
        "voice": 'ko-KR-SunHiNeural',
        # 跟读版先由英语男声读词，再由韩语女声跟读。
        "teaching_language": "en",
        # 问答版由韩语男声提问，韩语女声回答。
        "question_voice": "ko-KR-InJoonNeural",
        "question_text": "이게 뭐예요?",
    },
}

# 各语言的昵称、图标和背景。文件从 infrastructure/static 读取，也可填绝对路径。
# nickname 留空隐藏昵称；icon_file 指定图标；background_file 为 None 时使用 background_color。
# 国旗按目标语言代码读取，例如 zh.png、ko.png。
CARD_VISUALS = {
    "zh": {
        # 卡片顶部的昵称，留空则隐藏。
        "nickname": 'Chinese Island',
        # 图标文件名或绝对路径，推荐透明 PNG。
        "icon_file": 'chinese-icon.png',
        # 背景图片文件名或绝对路径，None 表示使用纯色。
        "background_file": 'zh-background.jpg',
        # 纯色背景的颜色。
        "background_color": '#EBD7BC',
    },
    "ko": {
        # 卡片顶部的昵称，留空则隐藏。
        "nickname": '小岛韩语',
        # 图标文件名或绝对路径，推荐透明 PNG。
        "icon_file": 'korean-icon.png',
        # 背景图片文件名或绝对路径，None 表示使用纯色。
        "background_file": 'ko-background.jpg',
        # 纯色背景的颜色。
        "background_color": '#EBD7BC',
    },
}
