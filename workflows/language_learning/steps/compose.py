"""根据单词卡、配音与时间轴合成语言学习视频。"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageDraw

from media_factory_mcp.infrastructure.generate_shot import SHOT_RENDERER_VERSION, generate_shot_from_image
from workflows.language_learning.steps.cards import CARD_CANVAS_SIZE
from workflows.language_learning.errors.exceptions import VocabularyVideoError
from workflows.language_learning.infrastructure.languages import target_language_from_mode, teaching_language
from workflows.language_learning.steps.delivery import build_video_title
from workflows.language_learning.steps.ffmpeg import _executable, _probe
from workflows.language_learning.steps.files import safe_filename
from workflows.language_learning.steps.narration import _generate_timed_narration, concatenate_narration
from workflows.language_learning.steps.countdown import generate_countdown_sticker

VIDEO_SIZE = f"{CARD_CANVAS_SIZE[0]}x{CARD_CANVAS_SIZE[1]}"
QUIZ_VIDEO_FPS = 30
LANGUAGE_PAUSE_SECONDS = 0.3
WORD_PAUSE_SECONDS = 0.3


def _compose_language_video(
    shots: list[dict],
    output_path: str | Path,
    cache_dir: str | Path,
    *,
    size: str,
    tts_path: str | Path,
    opening_sfx: list[dict] | None = None,
) -> dict:
    """拼接语言学习画面，并混合配音和问答倒计时音效。"""
    cache_root = Path(cache_dir).resolve()
    segment_root = cache_root / "shots"
    segment_root.mkdir(parents=True, exist_ok=True)
    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    segments = []
    durations = []
    for index, shot in enumerate(shots, 1):
        segment_path = str(shot.get("segment_path") or "").strip()
        if segment_path:
            segment = Path(segment_path).resolve()
            if not segment.is_file():
                raise VocabularyVideoError(f"预渲染视频片段不存在：{segment}")
            durations.append(float(_probe(segment)["duration"]))
        else:
            image_path = Path(str(shot.get("image_path") or "")).resolve()
            if not image_path.is_file():
                raise VocabularyVideoError(f"视频卡片不存在：{image_path}")
            duration = float(shot.get("duration") or 0)
            if duration <= 0:
                raise VocabularyVideoError(f"镜头 {shot.get('id') or index} 时长必须大于 0")
            image_hash = hashlib.sha256(image_path.read_bytes()).hexdigest()
            signature = hashlib.sha256(json.dumps({
                "renderer_version": SHOT_RENDERER_VERSION,
                "image_sha256": image_hash,
                "size": size,
                "duration": duration,
                "motion": shot.get("motion"),
            }, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
            segment = segment_root / f"{index:02d}-{safe_filename(str(shot.get('id') or index))}.mp4"
            metadata = segment.with_suffix(".json")
            cached = False
            if segment.is_file() and metadata.is_file():
                try:
                    cached = json.loads(metadata.read_text(encoding="utf-8")).get("signature") == signature
                    if cached:
                        _probe(segment)
                except (OSError, ValueError, json.JSONDecodeError, VocabularyVideoError):
                    cached = False
            if not cached:
                rendered = generate_shot_from_image(
                    image_path,
                    segment,
                    size=size,
                    duration=duration,
                    motion=shot.get("motion"),
                )
                metadata.write_text(json.dumps({"signature": signature}, ensure_ascii=False), encoding="utf-8")
                durations.append(float(rendered["duration"]))
            else:
                durations.append(float(_probe(segment)["duration"]))
        segments.append(segment)

    ffmpeg = _executable("ffmpeg")
    body_path = cache_root / "body.mp4"
    with tempfile.TemporaryDirectory(prefix="language-concat-", dir=cache_root) as temporary:
        manifest = Path(temporary) / "segments.txt"
        entries = []
        for path in segments:
            escaped = path.as_posix().replace("'", "'\\''")
            entries.append(f"file '{escaped}'")
        manifest.write_text("\n".join(entries), encoding="utf-8")
        temporary_body = Path(temporary) / "body.mp4"
        concat = subprocess.run(
            [ffmpeg, "-nostdin", "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", str(manifest), "-c", "copy", str(temporary_body)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(120, sum(durations) * 3),
        )
        if concat.returncode != 0:
            raise VocabularyVideoError(f"语言学习画面拼接失败：{(concat.stderr or concat.stdout)[-2000:]}")
        _probe(temporary_body)
        os.replace(temporary_body, body_path)

    tts = Path(tts_path).resolve()
    if not tts.is_file():
        raise VocabularyVideoError(f"配音文件不存在：{tts}")
    audio_duration = float(_probe(tts)["duration"])
    body_duration = float(_probe(body_path)["duration"])
    video_padding = max(0.0, audio_duration - body_duration)
    sound_effects = list(opening_sfx or [])
    command = [ffmpeg, "-nostdin", "-hide_banner", "-y", "-i", str(body_path), "-i", str(tts)]
    for cue in sound_effects:
        effect_path = Path(str(cue.get("path") or "")).resolve()
        if not effect_path.is_file():
            raise VocabularyVideoError(f"问答倒计时音效不存在：{effect_path}")
        command.extend(["-i", str(effect_path)])
    filters = [
        f"[0:v]tpad=stop_mode=clone:stop_duration={video_padding:.9f},trim=duration={audio_duration:.9f},setpts=PTS-STARTPTS[v]"
    ]
    audio_labels = ["[1:a:0]"]
    for index, cue in enumerate(sound_effects):
        duration = max(0.05, float(cue.get("duration") or 0.05))
        start = max(0.0, float(cue.get("start") or 0))
        gain = float(cue.get("gain") or 1.0)
        label = f"sfx{index}"
        filters.append(
            f"[{index + 2}:a]atrim=0:{duration:.6f},asetpts=PTS-STARTPTS,aresample=48000,"
            f"aformat=channel_layouts=stereo,volume={gain:.3f},adelay={round(start * 1000)}:all=1[{label}]"
        )
        audio_labels.append(f"[{label}]")
    if sound_effects:
        filters.append("".join(audio_labels) + f"amix=inputs={len(audio_labels)}:duration=first:normalize=0[a]")
        audio_map = "[a]"
    else:
        audio_map = "1:a:0"
    command.extend([
        "-filter_complex", ";".join(filters), "-map", "[v]", "-map", audio_map,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
    ])
    temporary_output = output.with_name(f".{output.stem}-{uuid4().hex}.tmp.mp4")
    command.append(str(temporary_output))
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(180, body_duration * 10),
        )
        if result.returncode != 0:
            raise VocabularyVideoError(f"语言学习配音合成失败：{(result.stderr or result.stdout)[-2000:]}")
        final_duration = float(_probe(temporary_output)["duration"])
        os.replace(temporary_output, output)
    finally:
        temporary_output.unlink(missing_ok=True)
    return {
        "output_path": str(output),
        "duration": round(final_duration, 3),
        "body_duration": round(audio_duration, 3),
        "shot_count": len(shots),
        "cache_hit": False,
        "timings": {},
    }

def _build_hidden_quiz_card(card: Path, output_dir: Path, identifier: str) -> Path:
    """生成只保留主体图、隐藏下方答案文字的提问卡。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        with Image.open(card) as source:
            image = source.convert("RGB")
    except Exception as exc:
        raise VocabularyVideoError(f"无法读取问答版卡片：{card}") from exc
    background = image.getpixel((20, 20))
    ImageDraw.Draw(image).rectangle((0, 985, image.width, image.height), fill=background)
    path = output_dir / f"{identifier}-question.png"
    image.save(path, format="PNG", optimize=True)
    return path
def _render_countdown_segment(hidden_card: Path, sticker: dict, output_path: Path) -> Path:
    """把语言工作流生成的透明倒计时素材叠到提问卡答案区域。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VocabularyVideoError("找不到 ffmpeg，无法合成倒计时贴纸镜头")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration = float(sticker["duration"])
    completed = subprocess.run(
        [
            ffmpeg, "-y",
            "-loop", "1", "-framerate", str(QUIZ_VIDEO_FPS),
            "-t", f"{duration:.9f}", "-i", str(hidden_card),
            "-i", str(sticker["output_path"]),
            "-filter_complex",
            f"[0:v][1:v]overlay=x={int(sticker['x'])}:y={int(sticker['y'])}:format=auto:eof_action=endall[v]",
            "-map", "[v]", "-an", "-r", str(QUIZ_VIDEO_FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(output_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0 or not output_path.is_file():
        detail = (completed.stderr or completed.stdout or "").strip()[-2000:]
        raise VocabularyVideoError(f"倒计时贴纸镜头合成失败：{detail or '未知错误'}")
    return output_path
def _items(words: list[dict]) -> list[dict]:
    if not words:
        raise VocabularyVideoError("单词数据不能为空")
    result = []
    for index, item in enumerate(words, 1):
        row = {key: str(item.get(key) or "").strip() for key in ("english", "chinese", "target", "pronunciation")}
        if not all(row.values()):
            raise VocabularyVideoError(f"第 {index} 条单词缺少英语概念、中文释义、目标词或读音")
        result.append(row)
    return result
def _load_cards(card_dir: Path, words: list[dict]) -> list[Path]:
    if card_dir.suffix.lower() == ".zip" or card_dir.is_file():
        raise VocabularyVideoError(f"card_dirs 必须指向卡片文件夹，不要再传 zip：{card_dir}")
    if not card_dir.is_dir():
        raise VocabularyVideoError(f"卡片文件夹不存在：{card_dir}")
    paths = []
    for index, word in enumerate(words, 1):
        try:
            path = card_dir / f"{safe_filename(word['english'])}.png"
        except Exception as exc:
            raise VocabularyVideoError(str(exc)) from exc
        if not path.is_file():
            raise VocabularyVideoError(f"第 {index} 张卡片不存在，文件名必须是单词标题：{path}")
        paths.append(path)
    if len(paths) != len(words):
        raise VocabularyVideoError(f"卡片数量必须与单词数量一致，单词 {len(words)} 条、卡片 {len(paths)} 张：{card_dir}")
    return paths
def _one_mode(
    mode: str,
    card_dir: Path,
    words: list[dict],
    cache_root: Path,
    output_root: Path,
    topic: str,
    voices: dict[str, str],
    run_id: str,
) -> dict:
    rows, cards = _items(words), _load_cards(card_dir, words)
    language = target_language_from_mode(mode)
    teaching = teaching_language(language)
    target_key = "target"
    language_voices = voices.get(language, {})
    teaching_voice = str(language_voices.get("teaching") or "").strip()
    target_voice = str(language_voices.get("target") or "").strip()
    if not teaching_voice or not target_voice:
        raise VocabularyVideoError("voices 必须包含教学语言和目标语言的音色")

    timeline = []
    cursor = 0.0
    title = build_video_title(mode, topic, rows, "standard", run_id)
    segment_dir = cache_root / "segments" / "standard"
    segment_dir.mkdir(parents=True, exist_ok=True)
    script = []
    for word in rows:
        script.append({"text": word["english" if teaching == "en" else "chinese"], "voice": teaching_voice})
        script.append({"text": word[target_key], "voice": target_voice})
    try:
        tts = _generate_timed_narration(
            script,
            [pause for _ in rows for pause in (LANGUAGE_PAUSE_SECONDS, WORD_PAUSE_SECONDS)],
            segment_dir / "narration.wav",
        )
    except Exception as extra:
        raise VocabularyVideoError(f"原版配音失败：{extra}") from extra
    cues = tts["timeline"]
    if len(cues) != len(script):
        raise VocabularyVideoError(
            f"原版配音时间轴条数是 {len(cues)}，期望 {len(script)}"
        )
    shots = []
    for offset, (word, card) in enumerate(zip(rows, cards)):
        english_cue = cues[offset * 2]
        target_cue = cues[offset * 2 + 1]
        duration = float(target_cue["end"]) - float(english_cue["start"])
        if duration <= 0:
            raise VocabularyVideoError(f"第 {offset + 1} 个单词配音时长无效")
        shots.append({
            "id": f"w{offset + 1:02d}",
            "image_path": str(card),
            "duration": duration,
        })
        timeline.append({
            **word,
            "start": round(cursor, 3),
            "end": round(cursor + duration, 3),
            "duration": round(duration, 3),
        })
        cursor += duration

    try:
        video = _compose_language_video(
            shots,
            output_root / mode / "standard" / f"{safe_filename(topic)}.mp4",
            segment_dir / "final-cache",
            size=VIDEO_SIZE,
            tts_path=tts["output_path"],
        )
    except Exception as extra:
        raise VocabularyVideoError(f"原版拼接失败：{extra}") from extra
    part = {
        "part": 1,
        "output_path": video["output_path"],
        "title": title,
        "word_start": 1,
        "word_end": len(rows),
        "duration": round(video["duration"], 3),
    }
    (cache_root / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "video_format": "standard",
        "learning_mode": mode,
        "output_paths": [part["output_path"]],
        "video_parts": [part],
        "duration": round(cursor, 3),
        "word_count": len(rows),
        "timeline": timeline,
    }
def _one_quiz_mode(
    mode: str,
    card_dir: Path,
    words: list[dict],
    cache_root: Path,
    output_root: Path,
    topic: str,
    voices: dict[str, dict[str, str]],
    countdown_audio_path: Path,
) -> dict:
    """按实际词条数量生成看图倒计时问答版。"""
    rows, cards = _items(words), _load_cards(card_dir, words)
    language = target_language_from_mode(mode)
    teaching = teaching_language(language)
    target_key = "target"
    language_voices = voices.get(language, {})
    target_voice = str(language_voices.get("target") or "").strip()
    question_voice = language_voices["question"]
    question_text = language_voices["question_text"]
    if not target_voice or not question_voice:
        raise VocabularyVideoError("问答版必须包含提问男声和回答女声")
    if not countdown_audio_path.is_file():
        raise VocabularyVideoError(f"倒计时音轨不存在：{countdown_audio_path}")
    countdown_duration = _probe(countdown_audio_path)['duration']

    segment_dir = cache_root / "quiz"
    segment_dir.mkdir(parents=True, exist_ok=True)
    countdown_sticker = generate_countdown_sticker(
        segment_dir / "countdown.mov",
        CARD_CANVAS_SIZE[0],
        CARD_CANVAS_SIZE[1],
        countdown_duration,
        language,
    )
    countdown_video_duration = float(countdown_sticker["duration"])

    def _one_word_tts(index: int, word: dict) -> dict:
        return _generate_timed_narration(
            [
                {"text": question_text, "voice": question_voice, "rate": "+0%"},
                {"text": word[target_key], "voice": target_voice},
            ],
            [countdown_video_duration, WORD_PAUSE_SECONDS],
            segment_dir / "tts" / f"w{index:02d}" / "narration.wav",
            trim_question_end=language == "ko",
        )

    word_tts: list[dict | None] = [None] * len(rows)
    try:
        # 配音已在后台任务线程里，按词顺序做，避免再开线程池。
        for index, word in enumerate(rows, 1):
            word_tts[index - 1] = _one_word_tts(index, word)
    except Exception as exc:
        raise VocabularyVideoError(f"问答版配音失败：{exc}") from exc
    if any(item is None for item in word_tts):
        raise VocabularyVideoError("问答版存在未完成的单词配音")
    narration_path = concatenate_narration(_executable('ffmpeg'), [Path(item['output_path']) for item in word_tts if item is not None], segment_dir / 'narration.wav', '问答配音拼接', sample_rate=48000)

    shots: list[dict] = []
    countdown_audio_cues: list[dict] = []
    timeline: list[dict] = []
    cursor = 0.0
    quiz_card_dir = segment_dir / "cards"
    for index, (word, card) in enumerate(zip(rows, cards), 1):
        cues = word_tts[index - 1]["timeline"]
        if len(cues) != 2:
            raise VocabularyVideoError(f"第 {index} 个词的问答配音时间轴必须正好有 2 条")
        question_cue, answer_cue = cues
        answer_duration = float(answer_cue["duration"])
        prompt_duration = float(question_cue['speech_duration'])
        hidden_card = _build_hidden_quiz_card(card, quiz_card_dir, f"w{index:02d}")
        shots.append({
            "id": f"w{index:02d}-question",
            "image_path": str(hidden_card),
            "duration": prompt_duration,
        })
        countdown_segment = _render_countdown_segment(
            hidden_card,
            countdown_sticker,
            segment_dir / "countdown-segments" / f"w{index:02d}.mp4",
        )
        countdown_audio_cues.append({
            "path": str(countdown_audio_path),
            "start": cursor + prompt_duration,
            "duration": countdown_duration,
            "gain": 1.0,
        })
        shots.append({
            "id": f"w{index:02d}-countdown",
            "segment_path": str(countdown_segment),
        })
        shots.append({
            "id": f"w{index:02d}-answer",
            "image_path": str(card),
            "duration": answer_duration,
        })
        word_duration = prompt_duration + countdown_video_duration + answer_duration
        timeline.append({
            **word,
            "start": round(cursor, 3),
            "countdown_start": round(cursor + prompt_duration, 3),
            "answer_start": round(cursor + prompt_duration + countdown_video_duration, 3),
            "end": round(cursor + word_duration, 3),
            "duration": round(word_duration, 3),
        })
        cursor += word_duration

    title = build_video_title(mode, topic, rows, "quiz")
    try:
        video = _compose_language_video(
            shots,
            output_root / mode / "quiz" / f"{safe_filename(rows[0]['english'])}.mp4",
            segment_dir / "final-cache",
            size=VIDEO_SIZE,
            tts_path=narration_path,
            opening_sfx=countdown_audio_cues,
        )
    except Exception as exc:
        raise VocabularyVideoError(f"问答版拼接失败：{exc}") from exc
    (segment_dir / "timeline.json").write_text(
        json.dumps(timeline, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    part = {
        "part": 1,
        "output_path": video["output_path"],
        "title": title,
        "word_start": 1,
        "word_end": len(rows),
        "duration": round(video["duration"], 3),
    }
    return {
        "video_format": "quiz",
        "learning_mode": mode,
        "output_paths": [video["output_path"]],
        "video_parts": [part],
        "duration": round(video["duration"], 3),
        "word_count": len(rows),
        "timeline": timeline,
        "countdown_audio_path": str(countdown_audio_path),
        "countdown_duration": round(countdown_duration, 6),
        "countdown_video_duration": round(countdown_video_duration, 6),
    }
