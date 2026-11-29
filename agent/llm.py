"""创建 OpenAI 兼容模型，模型调用追踪交给 LangSmith。"""

import os

from langchain_openai import ChatOpenAI

from .settings import llm_configuration


def create_chat_model(settings, usage=None, streaming=False, read_only=False, tools_enabled=True):
    # 状态查询只读取检查点，不需要配置密钥，也不会请求模型。
    configuration = {"model": "checkpoint-reader", "api_key": "checkpoint-reader"} if read_only else llm_configuration()
    return ChatOpenAI(
        **configuration,
        timeout=settings.llm_timeout,
        max_retries=0,
        streaming=streaming,
        stream_usage=True,
        use_responses_api=False,
        model_kwargs={"parallel_tool_calls": False} if tools_enabled else {},
        callbacks=[usage] if usage else None,
    )


def model_input_capacity(model) -> int:
    """优先使用模型原生容量，未知模型通过运行配置补充。"""
    profile = model.profile or {}
    capacity = profile.get("max_input_tokens")
    if type(capacity) is int and capacity > 0:
        return capacity
    configured = os.getenv("AGENT_MAX_INPUT_TOKENS", "").strip()
    if not configured:
        raise ValueError("无法获取模型最大输入上下文，请按模型实际容量配置 AGENT_MAX_INPUT_TOKENS")
    try:
        capacity = int(configured)
    except ValueError as exc:
        raise ValueError("AGENT_MAX_INPUT_TOKENS 必须为正整数") from exc
    if capacity <= 0:
        raise ValueError("AGENT_MAX_INPUT_TOKENS 必须为正整数")
    model.profile = {**profile, "max_input_tokens": capacity}
    return capacity
