"""通过官方 MCP Adapter 加载业务工具并复用长连接。"""

import asyncio
import base64
import json
import os
import sys
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path

from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.config import get_stream_writer
from mcp.types import ImageContent, ResourceLink, TextContent

from .settings import ROOT, SERVERS
from .streaming import tool_event

# 只列经业务代码确认无写入的查询，用于重试和回执去重。
READ_ONLY = {
    "knowledge_list_writing_sources", "knowledge_list_bases", "knowledge_search", "knowledge_get", "knowledge_list", "knowledge_index_status",
    "finance_prepare_editorial", "finance_get_config", "finance_get_inventory",
    "finance_get_task", "language_learning_get_production_config",
    "language_learning_poll_task", "anime_get_production_config",
    "anime_get_task", "publishing_list_account_groups",
    "publishing_preview", "publishing_poll_task", "publishing_batch_status",
}


def compact_schema(schema):
    """移除 JSON Schema 展示标题和示例，保留参数语义、默认值与全部校验约束。"""
    if isinstance(schema, list):
        return [compact_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    result = {}
    for key, value in schema.items():
        if key in {"title", "examples", "$comment"}:
            continue
        if key in {"properties", "$defs", "definitions", "patternProperties"}:
            result[key] = {name: compact_schema(item) for name, item in value.items()}
        elif key in {"default", "const", "enum"}:
            result[key] = value
        else:
            result[key] = compact_schema(value)
    return result


def business_payload(result):
    """兼容项目服务的结构化回执和 JSON 文本回执。"""
    if isinstance(result.structuredContent, dict):
        return result.structuredContent
    text = "\n".join(block.text for block in result.content if block.type == "text")
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


class BusinessToolInterceptor:
    """在官方工具转换前处理后台等待、发布摘要和业务图片。"""

    def __init__(self, timeout):
        self.timeout = timeout

    async def __call__(self, request, handler):
        async def execute():
            return await asyncio.wait_for(handler(request), self.timeout)

        result = await execute()
        payload = business_payload(result)
        while ((request.name.endswith("_poll_task") or request.name in {"finance_get_task", "anime_get_task"})
               and isinstance(payload, dict) and payload.get("done") is False
               and not result.isError and not payload.get("error")
               and payload.get("status") not in {"failed", "cancelled"}):
            if request.runtime is not None:
                get_stream_writer()(tool_event(request.name, payload))
            await asyncio.sleep(15)
            result = await execute()
            payload = business_payload(result)
        if not isinstance(payload, dict):
            return result
        if request.name == "publishing_preview" and "tasks" in payload:
            from media_factory_mcp.publishing.workflows.responses import preview_summary
            payload = preview_summary(payload)
            result = result.model_copy(update={
                "structuredContent": payload,
                "content": [TextContent(type="text", text=json.dumps(payload, ensure_ascii=False)),
                            *[block for block in result.content if block.type != "text"]],
            })
        details = payload.get("result", payload)
        content = list(result.content)
        if isinstance(details, dict):
            for row in details.get("login_states", []):
                if row.get("screenshot_path"):
                    content.append(ImageContent(type="image", mimeType="image/png",
                        data=base64.b64encode(Path(row["screenshot_path"]).read_bytes()).decode()))
            for row in details.get("evidence", []):
                if row.get("cover"):
                    content.append(ResourceLink(type="resource_link", name="作品封面",
                        uri=row["cover"]["image_url"], mimeType="image/jpeg"))
        return result.model_copy(update={"content": content, "structuredContent": payload,
            "isError": bool(result.isError or payload.get("error") or payload.get("status") == "failed")})


class MCPTools:
    """使用 Adapter 管理会话和工具，保存服务说明与业务归属。"""

    def __init__(self, servers: list[str], session_timeout: float = 180, tool_timeout: float = 180):
        self.servers = servers
        self.stack = AsyncExitStack()
        self.tools = {}
        self.tool_servers = {}
        self.instructions = []
        self.interceptor = BusinessToolInterceptor(tool_timeout)
        environment = dict(os.environ)
        environment.update({"PYTHONSAFEPATH": "1", "PYTHONPYCACHEPREFIX": str(ROOT / "cache/pycache"),
                            "MEDIA_FACTORY_WORKSPACE": str(ROOT)})
        environment.setdefault("MEDIA_PUBLISHER_DIR", str(ROOT / "integrations/media-publisher"))
        self.client = MultiServerMCPClient({name: {
            "transport": "stdio", "command": sys.executable, "args": ["-m", SERVERS[name]],
            "env": environment, "cwd": str(ROOT),
            "session_kwargs": {"read_timeout_seconds": timedelta(seconds=session_timeout)},
        } for name in servers})

    async def __aenter__(self):
        try:
            for name in self.servers:
                session = await self.stack.enter_async_context(self.client.session(name, auto_initialize=False))
                initialization = await session.initialize()
                self.instructions.append(initialization.instructions or "")
                for tool in await load_mcp_tools(session, server_name=name,
                                                 tool_interceptors=[self.interceptor]):
                    if tool.name in self.tools:
                        raise ValueError(f"MCP 工具名称重复：{tool.name}")
                    self.tools[tool.name] = tool.model_copy(update={"args_schema": compact_schema(tool.args_schema)})
                    self.tool_servers[tool.name] = name
            return self
        except BaseException:
            await self.stack.aclose()
            raise

    async def __aexit__(self, *args):
        await self.stack.aclose()

    def registered_tools(self):
        return list(self.tools.values())

    def definitions(self):
        return [convert_to_openai_tool(tool) for tool in self.registered_tools()]

    def read_only(self, name):
        return name in READ_ONLY

    def scoped(self, servers, anime_tools):
        return ScopedTools(self, servers, anime_tools)


class ScopedTools:
    """仅向模型暴露当前业务的官方 Adapter 工具。"""

    def __init__(self, parent, servers, anime_tools):
        self.parent = parent
        self.names = {name for name, server in parent.tool_servers.items()
                      if server in servers and (server != "anime" or name in anime_tools)
                      and (server != "knowledge" or name in READ_ONLY)}
        self.instructions = [instructions for server, instructions in zip(parent.servers, parent.instructions)
                             if server in servers]

    def registered_tools(self):
        return [tool for tool in self.parent.registered_tools() if tool.name in self.names]

    def definitions(self):
        return [convert_to_openai_tool(tool) for tool in self.registered_tools()]

    def read_only(self, name):
        return self.parent.read_only(name)
