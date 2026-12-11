"""成片编码与拼接常量。须与 generate_shot 的帧率、编码、音轨一致，才能 copy 拼接。"""

from __future__ import annotations

from workflows.finance.production_config import VIDEO_ENCODING

VIDEO_FPS = 30
VIDEO_CODEC = VIDEO_ENCODING["video_codec"]
VIDEO_PRESET = VIDEO_ENCODING["preset"]
VIDEO_CRF = VIDEO_ENCODING["crf"]
VIDEO_TUNE_STILLIMAGE = "stillimage"
VIDEO_PIXEL_FORMAT = VIDEO_ENCODING["pixel_format"]
VIDEO_AUDIO_CODEC = VIDEO_ENCODING["audio_codec"]
VIDEO_AUDIO_RATE = VIDEO_ENCODING["audio_rate"]
VIDEO_AUDIO_CHANNELS = VIDEO_ENCODING["audio_channels"]
VIDEO_SHOT_RENDER_WORKERS = VIDEO_ENCODING["shot_render_workers"]
VIDEO_FFMPEG_TIMEOUT_SECONDS = 600
VIDEO_PROBE_TIMEOUT_SECONDS = 30
