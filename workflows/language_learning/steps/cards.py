"""按既定模板制作语言学习卡片。"""

import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from workflows.language_learning.errors.exceptions import CardCompositionError
from workflows.language_learning.infrastructure.fonts import noto_font
from workflows.language_learning.infrastructure.languages import (
    language_name,
    target_language_from_mode,
    teaching_language,
)
from workflows.language_learning.parameters import CARD_VISUALS
from workflows.language_learning.steps.files import safe_filename

CARD_CANVAS_SIZE = (1080, 1920)
SUBJECT_FRAME_ORIGIN = (335, 716)
SUBJECT_FRAME_SIZE = (410, 268)
CARD_TEXT_LAYOUT = {
    "topic": (540, 581, 54),
    "teaching": (540, 1046, 43),
    "target": (540, 1139, 88),
    "pronunciation": (540, 1249, 47),
    "chinese": (540, 1333, 48),
}

_CARD_DECORATION_LAYOUT = {'zh': {'icon_box': (347, 212, 92, 92), 'nickname_position': (465, 258), 'nickname_font_size': 40, 'flag_box': (428, 386, 224, 137)}, 'ko': {'icon_box': (408, 181, 108, 94), 'nickname_position': (513, 230), 'nickname_font_size': 40, 'flag_box': (434, 377, 211, 136)}}

_TEMPLATE_ROOT = Path(__file__).resolve().parents[1] / "infrastructure" / "static"


_SUBJECT_FRAME_BOX = (
    SUBJECT_FRAME_ORIGIN[0],
    SUBJECT_FRAME_ORIGIN[1],
    SUBJECT_FRAME_ORIGIN[0] + SUBJECT_FRAME_SIZE[0],
    SUBJECT_FRAME_ORIGIN[1] + SUBJECT_FRAME_SIZE[1],
)
_LAYOUT = {**CARD_TEXT_LAYOUT, "box": _SUBJECT_FRAME_BOX}


def _words(words: list[dict]) -> list[dict]:
    if not words:
        raise CardCompositionError("单词列表不能为空")
    rows = []
    for index, item in enumerate(words, 1):
        row = {key: str(item.get(key) or "").strip() for key in ("english", "chinese", "target", "pronunciation")}
        if not all(row.values()):
            raise CardCompositionError(f"第 {index} 个单词字段不完整")
        rows.append(row)
    return rows


def fit_subject_into_frame(
    subject_width: int,
    subject_height: int,
    frame_size: tuple[int, int] = SUBJECT_FRAME_SIZE,
) -> dict:
    """按卡片主体区等比缩放并居中。网页预览必须复用同一取整规则。"""
    frame_width, frame_height = frame_size
    if subject_width < 1 or subject_height < 1 or frame_width < 1 or frame_height < 1:
        raise CardCompositionError("主体图或卡片主体区尺寸无效")
    scale = min(frame_width / subject_width, frame_height / subject_height)
    width = max(1, round(subject_width * scale))
    height = max(1, round(subject_height * scale))
    return {
        "width": width,
        "height": height,
        "left": (frame_width - width) // 2,
        "top": (frame_height - height) // 2,
    }


def _paste_subject(card: Image.Image, subject: Image.Image, box: tuple[int, int, int, int]) -> None:
    fitted_box = fit_subject_into_frame(subject.width, subject.height, (box[2] - box[0], box[3] - box[1]))
    fitted = subject.resize((fitted_box["width"], fitted_box["height"]), Image.Resampling.LANCZOS)
    card.alpha_composite(fitted, (box[0] + fitted_box["left"], box[1] + fitted_box["top"]))


def _draw(draw, value: str, spec: tuple[int, int, int], language: str):
    value = unicodedata.normalize("NFC", value.strip())
    size = spec[2]
    try:
        font = noto_font(language, size)
    except (OSError, RuntimeError) as exc:
        raise CardCompositionError(str(exc)) from exc
    while draw.textlength(value, font=font) > CARD_CANVAS_SIZE[0] - 100 and size > 20:
        size -= 2
        font = noto_font(language, size)
    draw.text(spec[:2], value, font=font, fill="#111111", anchor="mm")


def _compose_cards_with_subjects(
    subjects: list[Image.Image],
    words: list[dict],
    learning_mode: str,
    topic_english: str,
    output_dir: str | Path,
    visual_parameters: dict,
) -> dict:
    """使用同一套模板渲染直接制作与预制包的单词卡。"""
    if len(subjects) != len(words):
        raise CardCompositionError("主体图数量必须与单词数量一致")
    language = target_language_from_mode(learning_mode)
    teaching = teaching_language(language)
    topic = re.sub(r"\s+", " ", str(topic_english or "").strip()).upper()
    if not topic:
        raise CardCompositionError("固定模板需要英文主题标题")
    rows, layout = _words(words), _LAYOUT
    visual_parameters = {**_CARD_DECORATION_LAYOUT["zh" if language == "zh" else "ko"], **visual_parameters}
    background_file = visual_parameters.get("background_file")
    background_path = Path(background_file) if background_file else None
    if background_path is not None and not background_path.is_absolute():
        background_path = _TEMPLATE_ROOT / background_path
    icon_path = _TEMPLATE_ROOT / str(visual_parameters["icon_file"])
    flag_path = _TEMPLATE_ROOT / f"{language}.png"
    for asset_path in (background_path, icon_path, flag_path):
        if asset_path is not None and not asset_path.is_file():
            raise CardCompositionError(f"卡片静态素材不存在：{asset_path}")
    output = Path(output_dir).resolve()
    if output.suffix.lower() == ".zip":
        raise CardCompositionError("output_dir 必须是卡片文件夹，不要再传 zip 路径")
    if output.exists() and not output.is_dir():
        raise CardCompositionError(f"output_dir 已存在且不是文件夹：{output}")
    output.mkdir(parents=True, exist_ok=True)
    card_paths = []
    if background_path is None:
        template = Image.new("RGB", CARD_CANVAS_SIZE, str(visual_parameters["background_color"]))
    else:
        with Image.open(background_path) as source:
            template = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), CARD_CANVAS_SIZE, method=Image.Resampling.LANCZOS)
    with Image.open(icon_path) as source:
        icon = ImageOps.exif_transpose(source).convert("RGBA")
        icon = icon.crop(icon.getchannel("A").getbbox())
        icon = ImageOps.contain(icon, tuple(visual_parameters["icon_box"][2:]), Image.Resampling.LANCZOS)
    with Image.open(flag_path) as source:
        flag_box = visual_parameters["flag_box"]
        flag = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGBA"), tuple(flag_box[2:]), method=Image.Resampling.LANCZOS)
    used_names: set[str] = set()
    for word, subject in zip(rows, subjects):
        card = template.copy().convert("RGBA")
        _paste_subject(card, subject, layout["box"])
        icon_x, icon_y, icon_width, icon_height = visual_parameters["icon_box"]
        icon_x += (icon_width - icon.width) // 2
        icon_y += (icon_height - icon.height) // 2
        card.alpha_composite(icon, (icon_x, icon_y))
        flag_x, flag_y, _, _ = flag_box
        card.alpha_composite(flag, (flag_x, flag_y))
        draw = ImageDraw.Draw(card)
        nickname = str(visual_parameters.get("nickname") or "").strip()
        if nickname:
            try:
                nickname_font = noto_font(language, int(visual_parameters["nickname_font_size"]))
            except (OSError, RuntimeError) as exc:
                raise CardCompositionError(str(exc)) from exc
            draw.text(tuple(visual_parameters["nickname_position"]), nickname, font=nickname_font, fill="#111111", anchor="lm")
        heading = f"{topic} IN {language_name(language, 'en').upper()}"
        _draw(draw, heading, layout["topic"], language)
        teaching_text = word["english"].upper() if teaching == "en" else word["chinese"]
        _draw(draw, teaching_text, layout["teaching"], language)
        _draw(draw, word["target"], layout["target"], language)
        _draw(draw, f"[{word['pronunciation']}]", layout["pronunciation"], language)
        if language == "ko" and teaching != "zh":
            _draw(draw, word["chinese"], layout["chinese"], "zh")
        try:
            name = f"{safe_filename(word['english'])}.png"
        except Exception as exc:
            raise CardCompositionError(str(exc)) from exc
        if name in used_names:
            raise CardCompositionError(f"卡片文件名冲突，标题必须唯一：{name}")
        used_names.add(name)
        path = output / name
        card.convert("RGB").save(path, format="PNG", optimize=True)
        card_paths.append(str(path))
    return {"output_dir": str(output), "card_paths": card_paths, "word_count": len(rows), "learning_mode": learning_mode}




def compose_fixed_cards_from_subjects(
    subject_paths: list[str | Path], words: list[dict], learning_mode: str, topic_english: str, output_dir: str | Path,
    visual_parameters: dict | None = None,
) -> dict:
    """直接使用十张已验收透明主体图拼卡，不重复执行定位和切图。"""
    if not subject_paths or len(subject_paths) != len(words):
        raise CardCompositionError("预制词包的主体图数量必须与单词数量一致")
    subjects = []
    for index, value in enumerate(subject_paths, 1):
        path = Path(value).resolve()
        if not path.is_file():
            raise CardCompositionError(f"第 {index} 张预制主体图不存在：{path}")
        with Image.open(path) as source:
            subject = ImageOps.exif_transpose(source).convert("RGBA")
            alpha = subject.getchannel("A")
            if alpha.getextrema()[0] >= 255:
                raise CardCompositionError(f"第 {index} 张预制主体图没有透明背景，不能用于词包")
            subjects.append(subject.copy())
    language = target_language_from_mode(learning_mode)
    return _compose_cards_with_subjects(
        subjects, words, learning_mode, topic_english, output_dir,
        visual_parameters or CARD_VISUALS[language],
    )
