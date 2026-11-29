"""媒体业务的执行边界、参数校验与调用回执中间件。"""

import hashlib
import json

from jsonschema import validate, ValidationError
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import ToolException
from langgraph.errors import GraphBubbleUp
from langgraph.types import interrupt

from .streaming import tool_payload



class BusinessExecutionMiddleware(AgentMiddleware):
    """在框架执行边界处理暂停、业务校验及跨系统调用回执。"""

    def __init__(self, tools, journal, task_id):
        self.mcp_tools, self.journal, self.task_id = tools, journal, task_id
        self.definitions = {item["function"]["name"]: item["function"]["parameters"]
                            for item in tools.definitions()} if tools else {}

    def check_pause(self):
        if self.journal and self.journal.paused(self.task_id):
            interrupt({"kind": "pause", "message": "任务已在操作边界暂停"})
            self.journal.clear_pause(self.task_id)

    async def abefore_model(self, state, runtime):
        self.check_pause()

    async def aafter_model(self, state, runtime):
        message = state["messages"][-1]
        if isinstance(message, AIMessage) and (message.invalid_tool_calls or
                message.response_metadata.get("finish_reason") == "length"):
            raise RuntimeError("模型返回不完整的输出或工具参数，已停止执行并保留检查点")

    async def awrap_tool_call(self, request, handler):
        self.check_pause()
        call = request.tool_call
        name, arguments = call["name"], call["args"]
        if name not in self.definitions:
            return await handler(request)

        def reply(value):
            failed = isinstance(value, dict) and (value.get("error") or value.get("status") == "failed")
            return ToolMessage(content=value if isinstance(value, list) else json.dumps(value, ensure_ascii=False), tool_call_id=call["id"],
                               name=name, status="error" if failed else "success")

        try:
            validate(arguments, self.definitions[name])
            if name == "finance_finalize_collection":
                for message in reversed(request.state["messages"]):
                    if not isinstance(message, ToolMessage):
                        continue
                    value = tool_payload(message)
                    if not isinstance(value, dict):
                        continue
                    context = value.get("result") if isinstance(value.get("result"), dict) else value
                    if context.get("context_path") != arguments["context_path"] or "pending" not in context:
                        continue
                    expected = {item["aweme_id"] for item in context["pending"]}
                    actual = [item["aweme_id"] for item in arguments["reviews"]]
                    if set(actual) != expected or len(actual) != len(expected):
                        raise ValueError("审核必须一次覆盖当前全部待审作品，不可拆成部分批次")
                    break
        except (ValidationError, ValueError) as exc:
            return reply({"error": str(exc)[:1000]})

        read_only = self.mcp_tools.read_only(name)
        scope = request.state["operation_scope"]
        canonical = json.dumps([scope, name, arguments], sort_keys=True, ensure_ascii=False)
        key = "read:" + call["id"] if read_only else hashlib.sha256(canonical.encode()).hexdigest()
        previous = self.journal.get(self.task_id, key)
        if previous:
            if previous[0] == "done":
                return reply(previous[1])
            if not read_only:
                return reply({"error": "上次操作结果不确定，不重复执行。请使用查询工具核对实际业务回执。",
                              "previous_error": previous[1]})
        self.journal.save(self.task_id, key, "uncertain")
        try:
            response = await handler(request)
        except GraphBubbleUp:
            raise
        except Exception as exc:
            tool_error = isinstance(exc, ToolException)
            error = {"error": str(exc) if tool_error else f"{type(exc).__name__}: {exc}"}
            # 工具明确拒绝或只读失败可记录完成；副作用异常保留不确定状态。
            status = "done" if read_only or tool_error else "uncertain"
            self.journal.save(self.task_id, key, status, error)
            return reply(error)
        if response.status == "error":
            result = {"error": response.content}
        else:
            result = tool_payload(response)
        failed = isinstance(result, dict) and (result.get("error") or result.get("status") == "failed")
        saved = response.content if not failed and isinstance(response.content, list) and any(
            block.get("type") != "text" for block in response.content if isinstance(block, dict)) else result
        self.journal.save(self.task_id, key, "done", saved)
        return reply(result) if failed else response
