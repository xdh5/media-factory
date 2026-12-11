"""从长视频原画面裁取财经竖版切片，保留贴图、字幕及运镜。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import unicodedata
from pathlib import Path

from workflows.finance.production_config import YOUTUBE_SHORT_STYLE
from tools.video.subtitle import generate_subtitles
from tools.video.subtitle._constants import SUBTITLE_FONT_DIRECTORY


def _filter_path(path: Path) -> str:
    return str(path.resolve()).replace('\\', '/').replace(':', '\\:').replace("'", "\\'")


def _display_title(text: str) -> str:
    """标题显示遵循字幕规则，只保留顿号。"""
    return ''.join(char for char in text if char == '、' or not unicodedata.category(char).startswith('P'))


def produce_youtube_short(manifest: dict) -> dict:
    """直接复用长片成品画面与原声，只编码一次竖版布局。"""
    style = {**YOUTUBE_SHORT_STYLE, **manifest.get("production_config", {}).get("youtube_short_style", {})}
    style["title_style"] = {**YOUTUBE_SHORT_STYLE["title_style"], **style["title_style"]}
    width, height = style["width"], style["height"]
    selection = manifest['youtube_short_selection']
    start_line, end_line = int(selection['start_line']), int(selection['end_line'])
    selected = [shot for shot in manifest['shots'] if any(start_line <= int(line[1:]) <= end_line for line in shot['line_ids'])]
    lines = selection['title_lines']
    if ''.join(lines) != manifest['title'] or len(lines) not in (1, 2):
        raise ValueError('Shorts标题须按完整长标题拆成一至两行')
    work = Path(manifest['cache_dir']) / 'youtube-short'
    work.mkdir(parents=True, exist_ok=True)
    output = Path(manifest['output_dir']) / 'youtube-short.mp4'
    start, end = selected[0]['audio_start'], selected[-1]['audio_end']
    duration = end - start
    cues = []
    for number, original in enumerate(lines):
        line = _display_title(original)
        cues.append({'start': 0, 'end': duration, 'text': line,
                     'style': {'font_size': min(style["title_font_size"], style["title_width"] // len(line)), 'primary_color': style["title_first_color"] if number == 0 else style["title_other_color"]},
                     'position': {'alignment': 5, 'x': width // 2, 'y': style["title_y"] + number * style["title_line_height"]}})
    ass = work / 'fixed-title.ass'
    generate_subtitles(cues, ass, width, height, style=style["title_style"])
    graph = ('[0:v]split=2[main][bg];'
             f'[main]scale={width}:{style["foreground_height"]},setsar=1[foreground];'
             f'[bg]scale={style["background_width"]}:{style["background_height"]}:force_original_aspect_ratio=increase,'
             f'crop={style["background_width"]}:{style["background_height"]},'
             f'boxblur={style["blur_radius"]}:{style["blur_power"]},eq=brightness={style["brightness"]},'
             f'scale={width}:{height}[background];'
             f'[background][foreground]overlay=0:{style["foreground_y"]},'
             f'drawbox=x=0:y={style["title_panel_y"]}:w={width}:h={style["title_panel_height"]}:'
             f'color={style["title_panel_color"]}:t=fill,'
             f"subtitles='{_filter_path(ass)}':fontsdir='{_filter_path(SUBTITLE_FONT_DIRECTORY)}'[out]")
    source = Path(manifest['video_path'])
    signature = hashlib.sha256((json.dumps({"selection": selection, "style": style}, sort_keys=True, ensure_ascii=False) + graph + ass.read_text(encoding='utf-8') + str(source.stat().st_mtime_ns)).encode()).hexdigest()
    stamp = work / 'video.signature'
    if not output.is_file() or not stamp.is_file() or stamp.read_text() != signature:
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-filter_complex_threads', '1',
                        '-ss', str(start), '-t', str(duration), '-i', str(source), '-filter_complex', graph,
                        '-map', '[out]', '-map', '0:a:0', '-c:v', style['video_codec'], '-preset', style['preset'], '-crf', str(style['crf']),
                        '-pix_fmt', style['pixel_format'], '-threads', str(style['threads']), '-c:a', style['audio_codec'], '-b:a', style['audio_bitrate'], '-movflags', '+faststart', str(output)], check=True)
        stamp.write_text(signature)
    description = Path(manifest['output_dir']) / 'youtube-description.txt'
    description.write_text(manifest['youtube_description'].rstrip() + '\n\n' + ' '.join('#' + tag.lstrip('#') for tag in manifest['youtube_hashtags']) + '\n', encoding='utf-8')
    return {'youtube_short_path': str(output), 'youtube_short_shot_ids': [shot['id'] for shot in selected],
            'youtube_short_source_start': start, 'youtube_short_source_end': end, 'youtube_description_path': str(description)}
