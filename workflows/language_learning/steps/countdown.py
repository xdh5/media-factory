"""生成问答版使用的透明倒计时贴纸。"""

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from workflows.language_learning.errors.exceptions import VocabularyVideoError
from workflows.language_learning.infrastructure.fonts import noto_font

COUNTDOWN_FPS = 30
COUNTDOWN_DIGITS = (3, 2, 1)


def generate_countdown_sticker(output_path: str | Path, canvas_width: int, canvas_height: int, duration: float, language: str) -> dict:
    """在工作流内生成带 Noto 数字的透明倒计时 MOV。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VocabularyVideoError("找不到 ffmpeg，无法生成问答版倒计时贴纸")
    frame_count = max(len(COUNTDOWN_DIGITS), round(duration * COUNTDOWN_FPS))
    rendered_duration = frame_count / COUNTDOWN_FPS
    diameter = max(120, round(264 * canvas_height / 1920))
    if diameter % 2:
        diameter += 1
    x = max(0, (canvas_width - diameter) // 2)
    center_y = round(1160 * canvas_height / 1920)
    y = max(0, min(canvas_height - diameter, center_y - diameter // 2))
    font_size = max(48, round(150 * canvas_height / 1920))
    try:
        font = noto_font(language, font_size)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        raise VocabularyVideoError(f"加载倒计时 Noto 字体失败：{exc}") from exc

    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="language-countdown-") as temporary:
        root = Path(temporary)
        for frame_index in range(frame_count):
            image = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            center = (diameter // 2, diameter // 2)
            radius = diameter // 2 - 4
            circle = (center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius)
            digit_index = min(len(COUNTDOWN_DIGITS) - 1, frame_index * len(COUNTDOWN_DIGITS) // frame_count)
            digit_start = digit_index * frame_count / len(COUNTDOWN_DIGITS)
            progress = min(1.0, (frame_index - digit_start + 1) / (frame_count / len(COUNTDOWN_DIGITS)))
            draw.pieslice(circle, start=-90, end=-90 + 360 * progress, fill=(255, 255, 255, 72))
            stroke = max(3, round(diameter * 0.03))
            draw.ellipse(circle, outline=(255, 255, 255, 255), width=stroke)
            inner = max(5, round(diameter * 0.05))
            draw.ellipse(
                (circle[0] + inner, circle[1] + inner, circle[2] - inner, circle[3] - inner),
                outline=(255, 255, 255, 255), width=max(2, stroke // 2),
            )
            draw.line((0, center[1], diameter, center[1]), fill=(255, 255, 255, 255), width=max(2, stroke // 2))
            draw.line((center[0], 0, center[0], diameter), fill=(255, 255, 255, 255), width=max(2, stroke // 2))
            digit = str(COUNTDOWN_DIGITS[digit_index])
            stroke_width = max(1, round(diameter * 0.012))
            digit_box = draw.textbbox((0, 0), digit, font=font, stroke_width=stroke_width)
            position = (
                round(center[0] - (digit_box[0] + digit_box[2]) / 2 + (8 if digit == "1" else 0)),
                round(center[1] - (digit_box[1] + digit_box[3]) / 2),
            )
            draw.text(position, digit, font=font, fill=(255, 255, 255, 255), stroke_width=stroke_width, stroke_fill=(120, 100, 100, 255))
            image.save(root / f"frame-{frame_index:04d}.png")
        completed = subprocess.run(
            [ffmpeg, "-y", "-framerate", str(COUNTDOWN_FPS), "-i", str(root / "frame-%04d.png"), "-an", "-c:v", "qtrle", "-pix_fmt", "argb", str(destination)],
            check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
    if completed.returncode != 0 or not destination.is_file():
        detail = (completed.stderr or completed.stdout or "").strip()[-2000:]
        raise VocabularyVideoError(f"生成倒计时贴纸失败：{detail or '未知 FFmpeg 错误'}")
    return {"output_path": str(destination), "width": diameter, "height": diameter, "x": x, "y": y, "loop": False, "duration": rendered_duration}
