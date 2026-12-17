"""财经视频左上角账号贴纸、底栏和人声点阵波形。"""

import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _footer_font(size: int, *, brand: bool = False) -> ImageFont.FreeTypeFont:
    if os.name == "nt":
        filename = "simkai.ttf" if brand else "msyh.ttc"
        return ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts" / filename), size)
    family = "Noto Serif CJK SC:weight=bold" if brand else "Noto Sans CJK SC"
    return _font_from_config(family, size)


def _font_from_config(family: str, size: int) -> ImageFont.FreeTypeFont:
    match = subprocess.check_output(
        ["fc-match", "--format=%{file}|%{index}", family], text=True, encoding="utf-8",
    )
    path, index = match.rsplit("|", 1)
    return ImageFont.truetype(path, size, index=int(index or 0))


def generate_rec_sticker(output_path: Path, canvas_height: int) -> dict:
    """左上角常驻大鹅说，红点每半秒切换一次。"""
    scale = max(canvas_height, 1) / 1080
    dot = max(1, round(27 * scale))
    font_size = max(12, round(72 * scale))
    if os.name == "nt":
        font = ImageFont.truetype("NotoSansSC-VF.ttf", font_size)
        font.set_variation_by_axes([700])
    else:
        font = _font_from_config("Noto Sans CJK SC:lang=zh:weight=bold", font_size)
    gap, pad_x, pad_y = round(11 * scale), round(21 * scale), round(11 * scale)
    margin_x, margin_y = round(36 * scale), round(28 * scale)
    spacing = round(3 * scale)
    glyphs = []
    cursor = 0
    for index, character in enumerate("大鹅说"):
        bbox = font.getbbox(character)
        if index:
            cursor += spacing
        glyphs.append((character, cursor - bbox[0]))
        cursor += max(1, bbox[2] - bbox[0])
    text_top = min(font.getbbox(char)[1] for char in "大鹅说")
    text_bottom = max(font.getbbox(char)[3] for char in "大鹅说")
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

    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{width}x{height}", "-framerate", "2", "-i", "pipe:0",
        "-vf", "fps=30", "-c:v", "qtrle", str(destination),
    ], input=draw_frame(True).tobytes() + draw_frame(False).tobytes(), check=True)
    return {"output_path": str(destination), "x": margin_x, "y": margin_y, "loop": True}


def generate_brand_footer(directory: Path, width: int, height: int, tts_path: str | Path) -> dict:
    """词条固定在人声波形下方，整条配音共用一条时间轴。"""
    scale = height / 1080
    strip_height = round(68 * scale)
    footer_height = round(91 * scale) * 2
    strip = Image.new("RGBA", (width, strip_height), (0, 0, 0, 106))
    draw = ImageDraw.Draw(strip)
    label = _footer_font(round(32 * scale))
    brand = _footer_font(round(49 * scale), brand=True)
    middle = strip_height / 2
    for center, word in zip((0.115, 0.365, 0.635, 0.885), ("财富研习", "强者思维", "认知觉醒", "人性解读")):
        for i, char in enumerate(word):
            x = width * center + (i - 1.5) * 42 * scale
            draw.text((x, middle), char, font=label, anchor="mm", fill="white")
    for center in (0.24, 0.76):
        draw.line((width * center, middle * 0.53, width * center, middle * 1.47),
                  fill="white", width=round(4 * scale))
    draw.text((width / 2, middle), "大鹅说", font=brand, anchor="mm",
              fill="white", stroke_width=round(2 * scale))

    # 每帧取一段单声道样本，用近邻放大保留颗粒。音量增益仅用于绘制波形。
    samples = round(width * 0.39 / 3)
    wave_height = round(36 * scale)
    wave_width = samples * 3
    baseline_left = (width - wave_width) // 2
    baseline_top = wave_height * 3 // 2
    decoration = Image.new("RGBA", (width, footer_height))
    decoration.paste(strip, (0, footer_height - strip_height))
    ImageDraw.Draw(decoration).rectangle(
        (baseline_left, baseline_top, baseline_left + wave_width - 1, baseline_top + 1),
        fill=(255, 255, 255, 191),
    )
    decoration_path = directory / "brand-footer-decoration.png"
    decoration.save(decoration_path)

    destination = directory / "brand-footer.mov"
    filters = (
        f"[0:a]aformat=channel_layouts=mono,aresample={samples * 3 * 30},volume=0.8,"
        f"showwaves=s={samples}x{wave_height}:mode=point:n=3:colors=white:draw=full,"
        f"format=rgba,scale=iw*3:ih*3:flags=neighbor,"
        f"pad={width}:{footer_height}:(ow-iw)/2:0:color=black@0[wave];"
        "[wave][1:v]overlay=format=rgb,format=argb[out]"
    )
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(tts_path), "-i", str(decoration_path),
        "-filter_complex", filters, "-map", "[out]", "-an", "-c:v", "qtrle", str(destination),
    ], check=True)
    return {"output_path": str(destination), "x": 0, "y": height - footer_height, "loop": False}
