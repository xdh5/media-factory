"""财经实拍视频和素材清单。"""

import hashlib
import json
from pathlib import Path

from workflows.finance.parameters import STORYBOARD_CONTEXT_FILE_NAME
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.steps.storyboard import parse_storyboard
from workflows.finance.steps.drafts import load_draft
from .pexels_materials import prepare_pexels_materials


def prepare_shot_materials(draft_path: str | Path, progress=None) -> dict:
    """逐镜按定稿搜索词下载实拍素材。"""
    resolved_draft, draft = load_draft(draft_path, "财经稿件")
    cache_root = Path(draft["cache_dir"])
    _, context = load_draft(cache_root / STORYBOARD_CONTEXT_FILE_NAME, "配音上下文")
    shots = parse_storyboard(draft["storyboard"], context["timeline"])
    videos = prepare_pexels_materials(shots, cache_root, progress)
    manifest_path = cache_root / "video-material-manifest.json"
    manifest = {"videos": videos,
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
    """使用预处理后的实拍片段。"""
    if Path(manifest["metadata"]["draft_path"]).resolve() != resolved_draft:
        raise WorkflowStepError("素材清单不属于当前稿件")
    for shot in shots:
        shot.update(manifest["videos"][shot["id"]])
