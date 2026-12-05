"""生成配音错误定义。

错误带 code / message / details，to_dict() 输出 JSON 友好结构，
MCP 工具层捕获后可直接序列化返回给 agent：
    {"error": {"code": "UNSUPPORTED_VOICE", "message": "...", "details": {...}}}
"""

from __future__ import annotations

__all__ = [
    "TTSError",
    "EmptyTextError",
    "SynthesisError",
    "InvalidParameterError",
    "InvalidOutputPathError",
    "FFmpegNotFoundError",
    "AudioProcessingError",
    "FishAudioCredentialError",
]


class TTSError(Exception):
    """TTS 错误基类。子类通过 code 声明错误码。"""

    code = "TTS_ERROR"

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class EmptyTextError(TTSError):
    """待合成文本为空。"""

    code = "EMPTY_TEXT"


class SynthesisError(TTSError):
    """语音服务合成失败。"""

    code = "SYNTHESIS_FAILED"


class InvalidParameterError(TTSError):
    """输入参数无效。"""

    code = "INVALID_PARAMETER"

    def __init__(self, parameter: str, message: str):
        super().__init__(message, {"parameter": parameter})


class InvalidOutputPathError(TTSError):
    """输出路径扩展名与语音服务的音频格式不一致。"""

    code = "INVALID_OUTPUT_PATH"

    def __init__(self, output_path: str, required_extension: str):
        super().__init__(
            f"输出必须使用 {required_extension} 扩展名，当前路径为 {output_path!r}",
            {"output_path": output_path, "required_extension": required_extension},
        )


class FFmpegNotFoundError(TTSError):
    """Docker 镜像中没有可用的 FFmpeg。"""

    code = "FFMPEG_NOT_FOUND"

    def __init__(self):
        super().__init__("未找到 FFmpeg，请确认 Docker 镜像已正确安装 ffmpeg")


class AudioProcessingError(TTSError):
    """静音处理、WAV 读取或音频拼接失败。"""

    code = "AUDIO_PROCESSING_FAILED"


class FishAudioCredentialError(TTSError):
    """Fish Audio API Key 未配置（环境变量 FISH_AUDIO_API_KEY 缺失）。"""

    code = "FISH_AUDIO_CREDENTIAL_MISSING"
