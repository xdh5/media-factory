"""财经分镜图片、运镜和素材清单。"""

import hashlib
import json
import random
from pathlib import Path

from workflows.finance.parameters import IMAGE_MOTION_EFFECTS, STORYBOARD_CONTEXT_FILE_NAME
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.steps.storyboard import parse_storyboard
from workflows.finance.steps.drafts import load_draft
from workflows.finance.infrastructure.storyboard_images import save_storyboard_images, bind_storyboard_images


def select_image_motions(shot_ids) -> dict[str, dict]:
    """按镜头顺序选择运镜，排除上一镜头使用的动画。"""
    selected = {}
    previous = None
    for shot_id in sorted(shot_ids, key=lambda value: int(value.rsplit('-', 1)[-1])):
        candidates = [effect for effect in IMAGE_MOTION_EFFECTS if effect['name'] != previous]
        effect = dict(random.choice(candidates))
        selected[shot_id] = effect
        previous = effect['name']
    return selected


def prepare_image_materials(draft_path: str | Path, image_paths: list[str]) -> dict:
    """接收宿主按镜头顺序生成的图片，保存为工作流素材清单。"""
    resolved_draft, draft = load_draft(draft_path, "财经稿件")
    cache_root = Path(draft["cache_dir"])
    _, context = load_draft(cache_root / STORYBOARD_CONTEXT_FILE_NAME, "配音上下文")
    shots = parse_storyboard(draft["storyboard"], context["timeline"])
    images = {}
    for shot, supplied_path in zip(shots, image_paths):
        path = Path(supplied_path).resolve()
        images[shot["id"]] = str(path)
    save_storyboard_images(draft["source_aweme_id"], draft["storyboard"], images)
    bind_storyboard_images(draft)
    manifest_path = cache_root / "generated-images" / "image-material-manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"images": images, "image_motion": select_image_motions(images),
                "normalized_cfr": True,
                "metadata": {"draft_path": str(resolved_draft),
                             "storyboard_text": draft["storyboard"],
                             "storyboard_sha256": _storyboard_hash(draft["storyboard"])},
                "manifest_path": str(manifest_path)}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _storyboard_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _load_saved_storyboard(material_metadata: dict) -> str:
    saved = material_metadata["storyboard_text"]
    expected_hash = material_metadata["storyboard_sha256"]
    if _storyboard_hash(saved) != expected_hash:
        raise WorkflowStepError("已保存的分镜文本损坏，请重新准备镜头素材")
    return saved


def _apply_material(manifest: dict, shots: list[dict], *, resolved_draft: Path) -> None:
    """将完整分镜图片和运镜设置挂载到本次镜头。"""
    if Path(manifest["metadata"]["draft_path"]).resolve() != resolved_draft:
        raise WorkflowStepError("素材清单不属于当前稿件")
    images = manifest["images"]
    for shot in shots:
        shot["image_path"] = images[shot["id"]]
        shot["frame_path"] = shot["image_path"]
        shot["motion"] = manifest["image_motion"][shot["id"]]
        print(f"[图片动效 {shot['id']}] {shot['motion']['name']}，时长 {shot['duration']:.3f} 秒", flush=True)
