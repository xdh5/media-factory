"""财经视频的配音、画面、字幕、贴纸、音乐和短片参数。"""

VIDEO_SIZE = "1920x1080"
IMAGE_MOTION_EFFECTS = (
    {"name": "缓慢放大", "zoom_from": 1.00, "zoom_to": 1.10},
    {"name": "缓慢缩小", "zoom_from": 1.10, "zoom_to": 1.00},
    {"name": "从上向下", "zoom_from": 1.12, "zoom_to": 1.12, "pan_from_y": 0.0, "pan_to_y": 1.0},
    {"name": "从下向上", "zoom_from": 1.12, "zoom_to": 1.12, "pan_from_y": 1.0, "pan_to_y": 0.0},
)

DEFAULT_SUBTITLE_STYLE = {
    "preset": "karaoke", "font": "PUTUI", "bold": True, "primary_color": "#FFFFFF",
    "highlight_color": "#FFD54A", "font_size": 76,
    "canvas_width_ratio": 0.97, "letter_spacing": 2, "max_lines": 1,
    "word_wrap_after": 20, "word_wrap_line_length": 20,
    "border_style": 3, "outline": 14, "outline_color": "&H46282828", "shadow": 0,
}
DEFAULT_SUBTITLE_POSITION = {"alignment": 2, "margin_vertical_ratio": 0.1}
DEFAULT_HOOK_SUBTITLE_POSITION = {"alignment": 2, "margin_vertical_ratio": 0.1}
DEFAULT_HOOK_TITLE_STYLE = {"font": "Source Han Sans SC Heavy", "font_size": 165, "bold": False, "outline": 7}
DEFAULT_HOOK_TITLE_POSITION = {"alignment": 5, "margin_vertical_ratio": 0.4}
DEFAULT_HOOK_TITLE_SINGLE_COLOR = "#E30F13"
DEFAULT_HOOK_TITLE_FIRST_LINE_COLOR = "#E30F13"
DEFAULT_HOOK_TITLE_OTHER_LINE_COLOR = "#E30F13"
DEFAULT_HOOK_TITLE_DARK_OUTLINE = "#000000"
DEFAULT_HOOK_TITLE_LIGHT_OUTLINE = "#FFFFFF"
DEFAULT_HOOK_TITLE_LINE_HEIGHT = 1.26

# 动画时间单位为毫秒，缩放值为百分比。
HOOK_TITLE_ANIMATION = {
    "width_ratio": 0.8, "stagger_ms": 180, "stagger_duration_ratio": 0.1,
    "enter_ms": 360, "enter_duration_ratio": 0.25, "settle_ms": 120,
    "exit_lead_ms": 500, "exit_ms": 300,
    "start_scale_x": 85, "start_scale_y": 60,
    "overshoot_scale_x": 105, "overshoot_scale_y": 112,
}

# 贴纸尺寸以 1080 高度画布为基准，位置为左上角像素坐标。
STICKER_STYLE = {
    "text": "大鹅说", "font_family": "Noto Sans CJK SC", "font_size": 72,
    "text_color": "#FFFFFF", "background_color": "#00000099", "dot_color": "#FF2D2D",
    "dot_enabled": True, "dot_size": 27, "blink_seconds": 0.5,
    "gap": 11, "padding_x": 21, "padding_y": 11, "letter_spacing": 3,
    "margin_x": 36, "margin_y": 28, "corner_radius": 15,
}

INTRO_ANIMATION = {
    "first_slide_seconds": 0.675, "second_slide_start_seconds": 0.0,
    "slide_in_seconds": 0.675, "hold_seconds": 0.5, "card_scale": 2 / 3,
    "flash_seconds": 0.18, "photo_expand_seconds": 0.5,
    "shadow_margin": 96, "shadow_offset_x": 24, "shadow_offset_y": 36,
    "shadow_opacity": 0.52, "shadow_blur": 40,
    "page_flip_count": 9, "page_flip_seconds": 0.18,
    "page_flip_min_zoom_seconds": 0.6, "page_flip_zoom_to": 1.18,
}
INTRO_AUDIO = {
    "alert_path": "tools/video/static/sfx/shuidi.wav", "alert_gain": 0.2268,
    "shutter_path": "tools/video/static/sfx/shutter.wav", "shutter_seconds": 0.456,
    "shutter_gain": 0.254016, "page_flip_gain": 1.15,
}

VIDEO_ENCODING = {
    "video_codec": "libx264", "preset": "veryfast", "crf": 21,
    "pixel_format": "yuv420p", "audio_codec": "aac", "audio_rate": 48_000,
    "audio_channels": 2, "threads": 4, "audio_bitrate": "192k", "shot_render_workers": 4,
}

YOUTUBE_SHORT_STYLE = {
    **VIDEO_ENCODING,
    "width": 1080, "height": 1920, "foreground_height": 608, "foreground_y": 600,
    "background_width": 270, "background_height": 480,
    "blur_radius": 12, "blur_power": 2, "brightness": -0.20,
    "title_font_size": 80, "title_width": 920, "title_y": 310, "title_line_height": 100,
    "title_first_color": "#FFFFFF", "title_other_color": "#FFE600",
    "title_style": {"bold": True, "outline": 3, "canvas_width_ratio": 0.9},
    "title_panel_y": 200, "title_panel_height": 260, "title_panel_color": "black@0.35",
}

DEFAULT_PRODUCTION_CONFIG = {
    "tts_config": {"voice": "fish:28df7fe4d3ec45f692af03d0a372805b", "rate": "+10%"},
    "production_config": {
        "bgm_path": "tools/video/static/bgm/easy-lemon-kevin-macleod.mp3",
        "bgm_gain": 0.168, "bgm_start_seconds": 0,
        "bgm_fade_in_seconds": 1.0, "bgm_fade_out_seconds": 2.0,
        "intro": "slide_in_shutter", "intro_sfx_path": None,
        "shot_stickers": ["account"], "sticker_style": STICKER_STYLE,
        "subtitle_style": DEFAULT_SUBTITLE_STYLE, "subtitle_position": DEFAULT_SUBTITLE_POSITION,
        "hook_lines": None, "hook_title_field": "short_title", "hook_title_text": "", "hook_title_lines": None,
        "hook_subtitle_position": DEFAULT_HOOK_SUBTITLE_POSITION,
        "hook_title_style": DEFAULT_HOOK_TITLE_STYLE, "hook_title_position": DEFAULT_HOOK_TITLE_POSITION,
        "hook_title_single_color": DEFAULT_HOOK_TITLE_SINGLE_COLOR,
        "hook_title_first_line_color": DEFAULT_HOOK_TITLE_FIRST_LINE_COLOR,
        "hook_title_other_line_color": DEFAULT_HOOK_TITLE_OTHER_LINE_COLOR,
        "hook_title_dark_outline": DEFAULT_HOOK_TITLE_DARK_OUTLINE,
        "hook_title_light_outline": DEFAULT_HOOK_TITLE_LIGHT_OUTLINE,
        "hook_title_line_height": DEFAULT_HOOK_TITLE_LINE_HEIGHT,
        "hook_title_animation": HOOK_TITLE_ANIMATION, "youtube_short_style": YOUTUBE_SHORT_STYLE,
    },
}
