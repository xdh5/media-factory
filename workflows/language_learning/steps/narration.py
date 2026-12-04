"""生成语言学习视频所需的配音和音频时间轴。"""

from pathlib import Path

from media_factory_mcp.infrastructure.generate_tts import generate_tts
from media_factory_mcp.infrastructure.generate_tts._pipeline import run_ffmpeg
from workflows.language_learning.steps.ffmpeg import _probe, _executable
def _generate_timed_narration(script: list[dict], pauses: list[float], output: Path, *, trim_question_end: bool = False) -> dict:
    """逐句合成完整语音，并在句尾追加指定时长的静音。"""
    segments = []
    timeline = []
    cursor = 0.0
    for index, (line, pause) in enumerate(zip(script, pauses), 1):
        result = generate_tts([line], output.parent / f"line-{index:02d}" / "speech.wav")
        speech_path = Path(result['output_path'])
        if trim_question_end and index == 1:
            # 提问结束后直接进入倒计时，去掉语音服务附带的尾部静音。
            trimmed_path = speech_path.with_name("question.wav")
            run_ffmpeg(_executable('ffmpeg'), ['-i', str(speech_path), '-af',
                'areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-50dB,areverse',
                '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', str(trimmed_path)], '去掉提问尾部静音')
            speech_path = trimmed_path
        speech_duration = float(_probe(speech_path)['duration'])
        pause_duration = max(0.0, float(pause))
        duration = speech_duration + pause_duration
        path = output.parent / f"line-{index:02d}" / "timed.wav"
        run_ffmpeg(_executable('ffmpeg'), ['-i', str(speech_path), '-af',
            f"aresample=48000,apad=pad_dur={pause_duration:.6f}",
            '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', str(path)], '编排配音停顿')
        segments.append(path)
        timeline.append({**line, 'start': cursor, 'end': cursor + duration,
                         'duration': duration, 'speech_duration': speech_duration})
        cursor += duration
    concatenate_narration(_executable('ffmpeg'), segments, output, '拼接业务配音', sample_rate=48000)
    return {'output_path': str(output), 'timeline': timeline, 'total_duration': cursor}
def concatenate_narration(ffmpeg: str, paths: list[Path], output: Path, context: str, *, sample_rate: int) -> Path:
    """按词序拼接问答配音，并统一采样率。"""
    import tempfile

    with tempfile.TemporaryDirectory(dir=output.parent) as temporary_dir:
        manifest = Path(temporary_dir) / "segments.txt"
        manifest.write_text("\n".join("file '" + str(path.resolve()).replace("\\", "/").replace("'", "'\\''") + "'" for path in paths), encoding="utf-8")
        run_ffmpeg(ffmpeg, ["-f", "concat", "-safe", "0", "-i", str(manifest), "-ar", str(sample_rate), "-ac", "1", "-c:a", "pcm_s16le", str(output)], context)
    return output
