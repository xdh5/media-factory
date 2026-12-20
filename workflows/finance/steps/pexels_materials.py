"""按镜头关键词选取实拍素材，生成无声视频片段。"""

import hashlib
import json
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.video.download_material import download_material
from tools.video.download_material.pexels import search_pexels
from tools.video.image_to_video._constants import SHOT_CODEC, SHOT_CRF, SHOT_FPS, SHOT_PRESET
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.infrastructure.video_composer._ffmpeg import _probe
from workflows.finance.parameters import PEXELS_FROST_OPACITY, VIDEO_SIZE


PEXELS_RESULTS_PER_SEARCH = 80
MAX_KEYWORDS_PER_SHOT = 3
# Pexels 接口返回的时长为取整秒数，预选时预留 0.5 秒余量，下载后再按 ffprobe 实际时长复核。
PEXELS_DURATION_SAFETY_MARGIN = 0.5


def _shot_queries(keywords: str) -> list[str]:
    """提取镜头最多 3 个不重复的英文搜索词（按原顺序）。"""
    seen: set[str] = set()
    queries: list[str] = []
    for token in str(keywords or "").split():
        word = token.lower()
        if word and word not in seen:
            seen.add(word)
            queries.append(word)
        if len(queries) == MAX_KEYWORDS_PER_SHOT:
            break
    return queries


def _search_cached(directory: Path, query: str) -> list[dict]:
    key = hashlib.sha256(f"{query}:{PEXELS_RESULTS_PER_SEARCH}".encode()).hexdigest()
    path = directory / f"{key}.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    results = search_pexels(query, limit=PEXELS_RESULTS_PER_SEARCH, target_size=VIDEO_SIZE)
    if results:
        path.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    return results


def _base_filter(width: str, height: str) -> str:
    return (
        f"fps={SHOT_FPS},scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,format=yuv420p"
    )


def _frost_chain(input_label: str, output_label: str) -> str:
    # 仅混入少量磨砂画面，保留原片的清晰度和色彩。
    return (
        f"[{input_label}]split[original][effect];"
        "[effect]eq=contrast=0.85:saturation=0.78,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.18:t=fill,gblur=sigma=0.55[frost];"
        f"[frost][original]blend=all_mode=normal:all_opacity={PEXELS_FROST_OPACITY}[{output_label}]"
    )


def _render_clip(sources: list[Path], clip: Path, frames: int, width: str, height: str) -> None:
    base = _base_filter(width, height)
    temporary = clip.with_suffix(".part.mp4")
    if len(sources) == 1:
        filters = base
        if PEXELS_FROST_OPACITY:
            filters += (
                ",split[original][effect];[effect]eq=contrast=0.85:saturation=0.78,"
                "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.18:t=fill,gblur=sigma=0.55[frost];"
                f"[frost][original]blend=all_mode=normal:all_opacity={PEXELS_FROST_OPACITY}"
            )
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(sources[0]),
            "-an", "-vf", filters, "-frames:v", str(frames), "-c:v", SHOT_CODEC,
            "-preset", SHOT_PRESET, "-crf", str(SHOT_CRF), "-threads", "2", str(temporary),
        ]
    else:
        inputs: list[str] = []
        chains: list[str] = []
        concat_inputs: list[str] = []
        for idx, source in enumerate(sources):
            inputs.extend(["-i", str(source)])
            chains.append(f"[{idx}:v]{base}[v{idx}]")
            concat_inputs.append(f"[v{idx}]")
        chains.append(f"{''.join(concat_inputs)}concat=n={len(sources)}:v=1:a=0[joined]")
        output_label = "joined"
        if PEXELS_FROST_OPACITY:
            chains.append(_frost_chain("joined", "out"))
            output_label = "out"
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-y", *inputs,
            "-filter_complex", ";".join(chains), "-map", f"[{output_label}]",
            "-an", "-frames:v", str(frames), "-c:v", SHOT_CODEC,
            "-preset", SHOT_PRESET, "-crf", str(SHOT_CRF), "-threads", "2", str(temporary),
        ]
    subprocess.run(command, check=True)
    temporary.replace(clip)


def _prepare_clip(
    directory: Path,
    shot: dict,
    initial_videos: list[dict],
    frames: int,
    acquire_next_video,
) -> dict:
    target_duration = frames / SHOT_FPS
    videos: list[dict] = list(initial_videos)
    sources: list[Path] = []
    actual_duration = 0.0

    def _download_and_probe(video: dict) -> float:
        source = directory / f"pexels-{video['id']}.mp4"
        if not source.is_file():
            download_material(video["download_url"], source)
        sources.append(source)
        return float(_probe(source)["duration"])

    for video in videos:
        actual_duration += _download_and_probe(video)

    # 若实际探测总时长仍短于镜头所需时长（预留 1 帧余量），继续顺延下载下一个未使用视频拼接，绝不循环。
    while actual_duration < target_duration + (1.0 / SHOT_FPS):
        extra_video = acquire_next_video()
        if extra_video is None:
            raise WorkflowStepError(
                f"{shot['id']} 可用 Pexels 视频总时长不足（实际 {actual_duration:.2f}s < 需要 {target_duration:.2f}s）：{shot['keywords']}"
            )
        videos.append(extra_video)
        actual_duration += _download_and_probe(extra_video)

    width, height = VIDEO_SIZE.split("x")
    filter_sig = f"{_base_filter(width, height)}|frost={PEXELS_FROST_OPACITY}|n={len(sources)}"
    filter_id = hashlib.sha256(filter_sig.encode()).hexdigest()[:12]
    video_ids_key = "-".join(v["id"] for v in videos)
    if len(video_ids_key) > 48:
        video_ids_key = hashlib.sha256(video_ids_key.encode()).hexdigest()[:16]
    clip = directory / f"{shot['id']}-{video_ids_key}-{frames}-{VIDEO_SIZE}-{filter_id}.mp4"
    if not clip.is_file():
        _render_clip(sources, clip, frames, width, height)

    first = videos[0]
    attributions = []
    for v in videos:
        if v["attribution"] not in attributions:
            attributions.append(v["attribution"])
    return {
        "segment_path": str(clip),
        "pexels_id": first["id"],
        "pexels_ids": [v["id"] for v in videos],
        "page_url": first["page_url"],
        "attribution": "; ".join(attributions),
        "videos": [
            {"pexels_id": v["id"], "page_url": v["page_url"], "attribution": v["attribution"]}
            for v in videos
        ],
    }


def prepare_pexels_materials(shots: list[dict], cache_root: Path, progress=None) -> dict:
    """每镜按最多 3 个关键词依次检索；时长不足时顺延拼接后续未使用视频，不循环。"""
    directory = cache_root / "stock-videos"
    directory.mkdir(parents=True, exist_ok=True)
    used: set[str] = set()
    search_cache: dict[str, list[dict]] = {}
    lock = threading.Lock()

    def _get_results(query: str) -> list[dict]:
        if query not in search_cache:
            search_cache[query] = _search_cached(directory, query)
        return search_cache[query]

    def _acquire_next(queries: list[str]) -> dict | None:
        with lock:
            for query in queries:
                results = _get_results(query)
                video = next((row for row in results if row["id"] not in used), None)
                if video is not None:
                    used.add(video["id"])
                    return video
            return None

    tasks = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for index, shot in enumerate(shots, 1):
            queries = _shot_queries(shot.get("keywords", ""))
            if not queries:
                raise WorkflowStepError(f"{shot['id']} 缺少 Pexels 搜索词")
            if progress:
                progress(f"搜索 Pexels 视频 {index}/{len(shots)}：{' / '.join(queries)}")
            # 按配音时间轴的起止帧取差，避免逐镜取整在长视频中累积偏差。
            frames = max(1, round(shot["audio_end"] * SHOT_FPS) - round(shot["audio_start"] * SHOT_FPS))
            target_duration = frames / SHOT_FPS

            selected: list[dict] = []
            estimated_duration = 0.0
            while not selected or estimated_duration < target_duration:
                video = _acquire_next(queries)
                if video is None:
                    break
                selected.append(video)
                raw_duration = float(video.get("duration") or 0)
                if raw_duration <= 0:
                    # 接口未提供有效时长时，交由下载后的 ffprobe 实际探测决定是否继续补片。
                    break
                estimated_duration += max(0.0, raw_duration - PEXELS_DURATION_SAFETY_MARGIN)

            if not selected:
                raise WorkflowStepError(
                    f"{shot['id']} 没有未使用的 Pexels 视频：{' / '.join(queries)}"
                )

            tasks[shot["id"]] = pool.submit(
                _prepare_clip,
                directory,
                shot,
                selected,
                frames,
                lambda q=queries: _acquire_next(q),
            )
    return {shot_id: task.result() for shot_id, task in tasks.items()}
