"""按缺图镜头的搜索词选取实拍素材，生成与图片镜头一致的无声视频片段。"""

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.video.download_material import download_material
from tools.video.download_material.pexels import search_pexels
from tools.video.image_to_video._constants import SHOT_CODEC, SHOT_CRF, SHOT_FPS, SHOT_PRESET
from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.parameters import PEXELS_FROST_OPACITY, VIDEO_SIZE


def _prepare_clip(directory: Path, shot: dict, video: dict) -> dict:
    source = directory / f"pexels-{video['id']}.mp4"
    if not source.is_file():
        download_material(video["download_url"], source)
    width, height = VIDEO_SIZE.split("x")
    # 按配音时间轴的起止帧取差，避免逐镜取整在长视频中累积偏差。
    frames = max(1, round(shot["audio_end"] * SHOT_FPS) - round(shot["audio_start"] * SHOT_FPS))
    filters = (f"fps={SHOT_FPS},scale={width}:{height}:force_original_aspect_ratio=increase,"
               f"crop={width}:{height},setsar=1,format=yuv420p")
    if PEXELS_FROST_OPACITY:
        # 仅混入少量磨砂画面，保留原片的清晰度和色彩。
        filters += (",split[original][effect];[effect]eq=contrast=0.85:saturation=0.78,"
                    "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.18:t=fill,gblur=sigma=0.55[frost];"
                    f"[frost][original]blend=all_mode=normal:all_opacity={PEXELS_FROST_OPACITY}")
    filter_id = hashlib.sha256(filters.encode()).hexdigest()[:12]
    clip = directory / f"{shot['id']}-{video['id']}-{frames}-{VIDEO_SIZE}-{filter_id}.mp4"
    if not clip.is_file():
        temporary = clip.with_suffix(".part.mp4")
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(source),
            "-an", "-vf", filters, "-frames:v", str(frames), "-c:v", SHOT_CODEC,
            "-preset", SHOT_PRESET, "-crf", str(SHOT_CRF), "-threads", "2", str(temporary),
        ], check=True)
        temporary.replace(clip)
    return {"segment_path": str(clip), "pexels_id": video["id"],
            "page_url": video["page_url"], "attribution": video["attribution"]}


def prepare_pexels_materials(shots: list[dict], cache_root: Path, progress=None) -> dict:
    """优先选时长充足且未使用过的素材，精确搜索无结果时逐步缩短关键词。"""
    directory = cache_root / "stock-videos"
    directory.mkdir(parents=True, exist_ok=True)
    used = set()
    tasks = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for index, shot in enumerate(shots, 1):
            words = shot["keywords"].split()
            if progress:
                progress(f"搜索 Pexels 视频 {index}/{len(shots)}：{shot['keywords']}")
            for end in range(len(words), 0, -1):
                query = " ".join(words[:end])
                key = hashlib.sha256(query.encode()).hexdigest()
                path = directory / f"{key}.json"
                if path.is_file():
                    results = json.loads(path.read_text(encoding="utf-8"))
                else:
                    results = search_pexels(query, target_size=VIDEO_SIZE)
                    if results:
                        path.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
                available = [row for row in results if row["id"] not in used]
                if available:
                    video = next((row for row in available if row["duration"] >= shot["duration"]), available[0])
                    used.add(video["id"])
                    tasks[shot["id"]] = pool.submit(_prepare_clip, directory, shot, video)
                    break
            else:
                raise WorkflowStepError(f"{shot['id']} 没有可用的 Pexels 视频：{shot['keywords']}")
    return {shot_id: task.result() for shot_id, task in tasks.items()}
