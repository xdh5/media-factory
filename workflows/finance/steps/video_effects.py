"""财经字幕分屏与片头画面动效。"""

from __future__ import annotations
from pathlib import Path
from workflows.finance.parameters import MCP_ID, SUBTITLE_PAGE_LENGTH
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.steps.storyboard import display_subtitle_text
from tools.video.subtitle import paginate_subtitle
import hashlib, json, random
from workflows.finance.infrastructure.generate_intro._constants import SFX_ALERT_GAIN, SFX_SHUTTER_GAIN, SFX_SHUTTER_PATH
from tools.video.image_to_video import ShotToolError
from workflows.finance.infrastructure.generate_intro import (
    INTRO_RENDERER_VERSION,
    SFX_ALERT_PATH,
    generate_intro,
)


def _with_display_text(shots: list[dict], subtitle_pages: dict | None = None) -> list[dict]:
    prepared: list[dict] = []
    for index, shot in enumerate(shots, 1):
        item = dict(shot)
        if item.get("subtitle") is not None:
            item["subtitle"] = display_subtitle_text(str(item.get("subtitle") or ""))
        lines = item.get("subtitle_lines")
        if isinstance(lines, list):
            cleaned = []
            for line in lines:
                row = dict(line)
                cleaned.extend({**row, **page} for page in paginate_subtitle(
                    str(row.get("text") or ""), float(row["start"]), float(row["end"]),
                    (subtitle_pages or {}).get(str(index)), max_characters=SUBTITLE_PAGE_LENGTH))
            item["subtitle_lines"] = cleaned
        prepared.append(item)
    return prepared


def _hash_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pick_page_flip_images(image_paths: list[str], last_path: str, seed: str) -> list[str]:
    resolved = [str(Path(path).resolve()) for path in image_paths]
    last = str(Path(last_path).resolve())
    others = [path for path in resolved if path != last]
    pool = others or resolved
    rng = random.Random(int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16], 16))
    pages: list[str] = []
    for _ in range(8):
        choices = [path for path in pool if not pages or path != pages[-1]] or pool
        pages.append(rng.choice(choices))
    pages.append(last)
    return pages


def _render_first_shot_cached(
    intro: str,
    intro_sfx_path: Path | None,
    shots: list[dict],
    shot: dict,
    segment_path: Path,
    *,
    force: bool,
) -> tuple[bool, list[dict]]:
    page_images: list[str] = []
    sfx_path = intro_sfx_path
    if intro == "page_flip":
        pool = [
            str(item.get("image_path") or item.get("frame_path") or "")
            for item in shots
        ]
        pool = [path for path in pool if path]
        seed = "|".join([MCP_ID, shot["id"]] + [_hash_file(path) for path in pool])
        page_images = _pick_page_flip_images(pool, shot["image_path"], seed)
    metadata_path = segment_path.with_suffix(".json")
    payload = {
        "version": 5,
        "intro": intro,
        "intro_renderer_version": INTRO_RENDERER_VERSION,
        "source_sha256": _hash_file(shot.get("image_path") or shot["segment_path"]),
        "page_image_sha256": [_hash_file(path) for path in page_images],
        "sfx_sha256": _hash_file(sfx_path) if intro == "page_flip" and sfx_path and sfx_path.is_file() else None,
        "alert_sha256": _hash_file(SFX_ALERT_PATH) if intro == "slide_in_shutter" and SFX_ALERT_PATH.is_file() else None,
        "duration": shot["duration"],
        "motion": shot.get("motion"),
    }
    signature = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if not force and segment_path.is_file() and metadata_path.is_file():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata["signature"] == signature:
            effects = metadata["opening_sfx"]
            if intro == "slide_in_shutter":
                gains = {SFX_ALERT_PATH.name: SFX_ALERT_GAIN, SFX_SHUTTER_PATH.name: SFX_SHUTTER_GAIN}
                for effect in effects:
                    effect["gain"] = gains[Path(effect["path"]).name]
            return True, effects
    try:
        if intro == "page_flip" and (sfx_path is None or not Path(sfx_path).is_file()):
            raise WorkflowStepError("片头音效不存在，请在 production_config.intro_sfx_path 指向实际文件")
        rendered = generate_intro(
            intro,
            segment_path,
            duration=shot["duration"],
            image_path=shot.get("image_path"),
            video_path=shot.get("segment_path"),
            image_paths=page_images or None,
            sfx_path=sfx_path,
            motion=shot.get("motion"),
        )
    except ShotToolError as extra:
        raise WorkflowStepError(extra.message, extra.details) from extra
    opening_sfx = list(rendered.get("opening_sfx") or [])
    temporary = metadata_path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(
            {"signature": signature, "shot_id": shot["id"], "opening_sfx": opening_sfx},
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    temporary.replace(metadata_path)
    return False, opening_sfx
