"""生成财经视频使用的 REC 贴纸。"""

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FPS = 30


def generate_rec_sticker(output_path: str | Path, canvas_height: int) -> dict:
    """生成红点闪烁、REC 字样常亮的透明循环贴纸。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("找不到 ffmpeg，无法生成财经 REC 贴纸")
    scale = max(canvas_height, 1) / 1080
    dot = max(1, round(27 * scale))
    font_size = max(12, round(72 * scale))
    fc_match = shutil.which("fc-match")
    if not fc_match:
        raise RuntimeError("找不到 fontconfig 的 fc-match，无法加载 Noto 字体")
    match = subprocess.run(
        [fc_match, "--format=%{family}|%{file}|%{index}", "Noto Sans CJK SC:lang=en:weight=bold"],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    family, font_path, font_index = match.rsplit("|", 2)
    if "Noto Sans CJK" not in family or not font_path:
        raise RuntimeError("系统未安装 Noto Sans CJK 字体")
    font = ImageFont.truetype(font_path, size=font_size, index=int(font_index or 0))
    gap, pad_x, pad_y = round(11 * scale), round(21 * scale), round(11 * scale)
    margin_x, margin_y = round(36 * scale), round(28 * scale)
    spacing = round(3 * scale)
    glyphs = []
    cursor = 0
    for index, character in enumerate("REC"):
        bbox = font.getbbox(character)
        if index:
            cursor += spacing
        glyphs.append((character, cursor - bbox[0]))
        cursor += max(1, bbox[2] - bbox[0])
    text_top = min(font.getbbox(char)[1] for char in "REC")
    text_bottom = max(font.getbbox(char)[3] for char in "REC")
    text_height = text_bottom - text_top
    content_height = max(dot, text_height)
    height = pad_y * 2 + content_height
    width = pad_x * 2 + dot + gap + cursor
    center_y = pad_y + content_height / 2
    text_y = round(center_y - (text_top + text_bottom) / 2)
    text_x = pad_x + dot + gap
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    def draw_frame(circle_on: bool) -> Image.Image:
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=max(2, round(15 * scale)), fill=(0, 0, 0, 153))
        if circle_on:
            circle_x = pad_x
            circle_y = round(center_y - dot / 2)
            draw.ellipse((circle_x, circle_y, circle_x + dot - 1, circle_y + dot - 1), fill=(255, 45, 45, 255))
        for character, offset in glyphs:
            draw.text((text_x + offset, text_y), character, font=font, fill=(255, 255, 255, 255))
        return image

    with tempfile.TemporaryDirectory(prefix="finance-rec-") as temporary:
        on = Path(temporary) / "on.png"
        off = Path(temporary) / "off.png"
        draw_frame(True).save(on)
        draw_frame(False).save(off)
        result = subprocess.run(
            [ffmpeg, "-y", "-loop", "1", "-framerate", str(FPS), "-t", "0.5", "-i", str(on),
             "-loop", "1", "-framerate", str(FPS), "-t", "0.5", "-i", str(off),
             "-filter_complex", f"[0:v]format=rgba[a];[1:v]format=rgba[b];[a][b]concat=n=2:v=1:a=0,fps={FPS},format=rgba",
             "-an", "-c:v", "qtrle", str(destination)],
            check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
    if result.returncode != 0 or not destination.is_file():
        detail = (result.stderr or result.stdout or "").strip()[-2000:]
        raise RuntimeError(f"生成财经 REC 贴纸失败：{detail or '未知 FFmpeg 错误'}")
    return {"output_path": str(destination), "width": width, "height": height, "x": margin_x, "y": margin_y, "loop": True}
