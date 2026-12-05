"""从图片生成镜头的编码参数。

镜头只出画面、无音轨；各工作流成片步骤再叠加配音和其他音轨。
"""

from __future__ import annotations

SHOT_RENDERER_VERSION = 20
SHOT_FPS = 30
SHOT_CODEC = "libx264"
SHOT_PRESET = "veryfast"
SHOT_CRF = 21
SHOT_TUNE_STILLIMAGE = "stillimage"
SHOT_PIXEL_FORMAT = "yuv420p"
# zoompan 在成品分辨率上会把缓慢平移取整到整像素。
# 输入保留 2 倍采样精度，运镜直接输出成品尺寸，避免生成 4 倍像素的中间帧。
SHOT_MOTION_INPUT_SCALE = 2
SHOT_MOTION_WORK_SCALE = 1
SHOT_RENDER_MIN_TIMEOUT_SECONDS = 360
SHOT_RENDER_TIMEOUT_PER_SECOND = 15
# 循环静图必须有限时长，否则 -shortest 停不住，每个镜头会编满超时时间。
SHOT_IMAGE_LOOP_PAD_SECONDS = 0.25
SHOT_PROBE_TIMEOUT_SECONDS = 30
