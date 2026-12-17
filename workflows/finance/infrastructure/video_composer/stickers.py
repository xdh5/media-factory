"""财经视频底部的账号栏和人声点阵波形。"""

import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _footer_font(size: int, *, brand: bool = False) -> ImageFont.FreeTypeFont:
    if os.name == "nt":
        filename = "simkai.ttf" if brand else "msyh.ttc"
        return ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts" / filename), size)
    family = "Noto Serif CJK SC:weight=bold" if brand else "Noto Sans CJK SC"
    match = subprocess.check_output(
        ["fc-match", "--format=%{file}|%{index}", family], text=True, encoding="utf-8",
    )
    path, index = match.rsplit("|", 1)
    return ImageFont.truetype(path, size, index=int(index or 0))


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
    strip_path = directory / "brand-strip.png"
    strip.save(strip_path)

    # 每帧取一段单声道样本，用近邻放大保留颗粒。音量增益仅用于绘制波形。
    samples = round(width * 0.39 / 3)
    wave_height = round(36 * scale)
    destination = directory / "brand-footer.mov"
    filters = (
        f"[0:a]aformat=channel_layouts=mono,aresample={samples * 3 * 30},volume=0.8,"
        f"showwaves=s={samples}x{wave_height}:mode=point:n=3:colors=white:draw=full,"
        f"format=rgba,scale=iw*3:ih*3:flags=neighbor,"
        f"pad={width}:{footer_height}:(ow-iw)/2:0:color=black@0,"
        f"drawbox=x=(iw-{samples * 3})/2:y={wave_height * 3 // 2}:w={samples * 3}:h=2:"
        "color=white@0.75:t=fill:replace=1[wave];"
        "[wave][1:v]overlay=0:H-h:format=rgb,format=argb[out]"
    )
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(tts_path), "-i", str(strip_path),
        "-filter_complex", filters, "-map", "[out]", "-an", "-c:v", "qtrle", str(destination),
    ], check=True)
    return {"output_path": str(destination), "x": 0, "y": height - footer_height, "loop": False}
