"""生成财经视频使用的账号贴纸。"""

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont
from workflows.finance.production_config import STICKER_STYLE
from ._constants import VIDEO_FPS

FPS = VIDEO_FPS


def generate_account_sticker(output_path: str | Path, canvas_height: int, style: dict | None = None) -> dict:
    """按配置生成账号文字与闪烁圆点的透明循环贴纸。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("找不到 ffmpeg，无法生成财经账号贴纸")
    settings = {**STICKER_STYLE, **(style or {})}
    text = settings["text"]
    scale = max(canvas_height, 1) / 1080
    dot = max(1, round(settings["dot_size"] * scale))
    font_size = max(12, round(settings["font_size"] * scale))
    fc_match = shutil.which("fc-match")
    if not fc_match:
        raise RuntimeError("找不到 fontconfig 的 fc-match，无法加载 Noto 字体")
    match = subprocess.run(
        [fc_match, "--format=%{family}|%{file}|%{index}", f'{settings["font_family"]}:lang=zh:weight=bold'],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    _, font_path, font_index = match.rsplit("|", 2)
    if not font_path:
        raise RuntimeError("找不到配置的贴纸字体")
    font = ImageFont.truetype(font_path, size=font_size, index=int(font_index or 0))
    gap, pad_x, pad_y = round(settings["gap"] * scale), round(settings["padding_x"] * scale), round(settings["padding_y"] * scale)
    margin_x, margin_y = round(settings["margin_x"] * scale), round(settings["margin_y"] * scale)
    spacing = round(settings["letter_spacing"] * scale)
    glyphs = []
    cursor = 0
    for index, character in enumerate(text):
        bbox = font.getbbox(character)
        if index:
            cursor += spacing
        glyphs.append((character, cursor - bbox[0]))
        cursor += max(1, bbox[2] - bbox[0])
    text_top = min(font.getbbox(char)[1] for char in text)
    text_bottom = max(font.getbbox(char)[3] for char in text)
    text_height = text_bottom - text_top
    dot_width = dot + gap if settings["dot_enabled"] else 0
    content_height = max(dot if settings["dot_enabled"] else 0, text_height)
    height = pad_y * 2 + content_height
    width = pad_x * 2 + dot_width + cursor
    center_y = pad_y + content_height / 2
    text_y = round(center_y - (text_top + text_bottom) / 2)
    text_x = pad_x + dot_width
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    def draw_frame(circle_on: bool) -> Image.Image:
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=max(2, round(settings["corner_radius"] * scale)), fill=ImageColor.getcolor(settings["background_color"], "RGBA"))
        if circle_on and settings["dot_enabled"]:
            circle_x = pad_x
            circle_y = round(center_y - dot / 2)
            draw.ellipse((circle_x, circle_y, circle_x + dot - 1, circle_y + dot - 1), fill=ImageColor.getcolor(settings["dot_color"], "RGBA"))
        for character, offset in glyphs:
            draw.text((text_x + offset, text_y), character, font=font, fill=ImageColor.getcolor(settings["text_color"], "RGBA"))
        return image

    with tempfile.TemporaryDirectory(prefix="finance-rec-") as temporary:
        on = Path(temporary) / "on.png"
        off = Path(temporary) / "off.png"
        draw_frame(True).save(on)
        draw_frame(False).save(off)
        result = subprocess.run(
            [ffmpeg, "-y", "-loop", "1", "-framerate", str(FPS), "-t", str(settings["blink_seconds"]), "-i", str(on),
             "-loop", "1", "-framerate", str(FPS), "-t", str(settings["blink_seconds"]), "-i", str(off),
             "-filter_complex", f"[0:v]format=rgba[a];[1:v]format=rgba[b];[a][b]concat=n=2:v=1:a=0,fps={FPS},format=rgba",
             "-an", "-c:v", "qtrle", str(destination)],
            check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
    if result.returncode != 0 or not destination.is_file():
        detail = (result.stderr or result.stdout or "").strip()[-2000:]
        raise RuntimeError(f"生成财经账号贴纸失败：{detail or '未知 FFmpeg 错误'}")
    return {"output_path": str(destination), "width": width, "height": height, "x": margin_x, "y": margin_y, "loop": True}
