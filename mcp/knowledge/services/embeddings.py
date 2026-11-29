"""兼容 Embeddings 协议的向量化服务，不调用文本生成接口。"""

from __future__ import annotations

from collections.abc import Callable

from langchain_openai import OpenAIEmbeddings
from openai import APIStatusError, OpenAIError
from langchain_core.embeddings import Embeddings

from ..config import EmbeddingProfile


def openai_compatible_embeddings(profile: EmbeddingProfile) -> OpenAIEmbeddings:
    """保留完整端点配置，通过官方集成处理兼容协议与批量请求。"""
    endpoint = profile.endpoint.rstrip("/")
    if not endpoint.endswith("/embeddings"):
        raise ValueError("OpenAI 兼容端点必须以 /embeddings 结尾")
    return OpenAIEmbeddings(
        model=profile.model,
        base_url=endpoint.removesuffix("/embeddings"),
        api_key=profile.api_key() or "not-required",
        dimensions=profile.dimensions if profile.request_dimensions else None,
        chunk_size=profile.batch_size,
        request_timeout=profile.timeout_seconds,
        max_retries=0,
        check_embedding_ctx_length=False,
        model_kwargs={"encoding_format": "float"},
    )


def embedding_error_message(error: OpenAIError) -> str:
    """仅返回服务状态，不将 SDK 的响应正文、请求或凭据写入业务回执。"""
    if isinstance(error, APIStatusError):
        return f"Embedding 服务返回 HTTP {error.status_code}"
    return "Embedding 请求未完成，请检查服务网络与配置"


_PROVIDERS: dict[str, Callable[[EmbeddingProfile], Embeddings]] = {
    "openai-compatible": openai_compatible_embeddings,
}


def register_embedding_provider(name: str, factory: Callable[[EmbeddingProfile], Embeddings]) -> None:
    """由项目代码注册适配器，不从外部配置动态导入任意代码。"""
    if name in _PROVIDERS:
        raise ValueError(f"Embedding 提供者已注册：{name}")
    _PROVIDERS[name] = factory


def create_embeddings(profile: EmbeddingProfile) -> Embeddings:
    if profile.provider not in _PROVIDERS:
        raise ValueError(f"未注册 Embedding 提供者：{profile.provider}")
    return _PROVIDERS[profile.provider](profile)
