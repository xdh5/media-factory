"""验证动态上下文容量、原生触发行为及业务恢复信息保护。"""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from langchain.agents.middleware.types import ModelRequest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
from langchain_openai import ChatOpenAI

from agent.agent import context_management_middleware, create_media_agent
from agent.llm import model_input_capacity
from agent.settings import AgentSettings


def context_model(capacity=None):
    """构造不会访问网络的未知模型，避免依赖供应商能力目录的变动。"""
    profile = {"tool_calling": True}
    if capacity is not None:
        profile["max_input_tokens"] = capacity
    return ChatOpenAI(model="context-capacity-example", api_key="unused", profile=profile)


class ModelInputCapacityTests(unittest.TestCase):
    """验证容量优先级以及缺失配置时的明确失败。"""

    def test_native_capacity_takes_priority_over_configuration(self):
        with patch.dict(os.environ, {"AGENT_MAX_INPUT_TOKENS": "invalid"}):
            self.assertEqual(model_input_capacity(context_model(128000)), 128000)

    def test_configured_capacity_preserves_other_profile_fields(self):
        model = context_model()
        with patch.dict(os.environ, {"AGENT_MAX_INPUT_TOKENS": "32768"}):
            self.assertEqual(model_input_capacity(model), 32768)
        self.assertEqual(model.profile["max_input_tokens"], 32768)
        self.assertTrue(model.profile["tool_calling"])

    def test_invalid_native_capacity_uses_configuration(self):
        for capacity in (None, 0, -1, True, "128000"):
            with self.subTest(capacity=capacity), patch.dict(
                os.environ, {"AGENT_MAX_INPUT_TOKENS": "65536"}
            ):
                self.assertEqual(model_input_capacity(SimpleNamespace(profile={"max_input_tokens": capacity})), 65536)

    def test_unknown_capacity_requires_configuration(self):
        with patch.dict(os.environ, {"AGENT_MAX_INPUT_TOKENS": ""}):
            with self.assertRaisesRegex(ValueError, "无法获取.*AGENT_MAX_INPUT_TOKENS"):
                model_input_capacity(context_model())

    def test_invalid_configuration_is_rejected(self):
        for value in ("0", "-1", "1.5", "unknown"):
            with self.subTest(value=value), patch.dict(os.environ, {"AGENT_MAX_INPUT_TOKENS": value}):
                with self.assertRaisesRegex(ValueError, "必须为正整数"):
                    model_input_capacity(context_model())

    def test_checkpoint_reader_does_not_require_capacity(self):
        with patch("agent.agent.create_chat_model", return_value=context_model()):
            graph = create_media_agent(None, None, None, AgentSettings(), "checkpoint-reader")
        self.assertIn("model", graph.get_graph().nodes)


class NativeContextManagementTests(unittest.TestCase):
    """验证原生中间件在比例边界附近的行为，避免调用真实模型。"""

    def middleware(self, capacity=100000):
        model = context_model(capacity)
        tools = [SimpleNamespace(name=name) for name in (
            "finance_get_config", "finance_start_production", "finance_get_task",
            "publishing_start_publish", "future_business_tool",
        )]
        return model, context_management_middleware(model, tools)

    def test_thresholds_follow_each_model_capacity(self):
        for capacity in (32768, 128000, 1000000):
            with self.subTest(capacity=capacity):
                _, (editing, summary) = self.middleware(capacity)
                self.assertEqual(editing.edits[0].trigger, capacity * 2 // 5)
                self.assertEqual(summary.trigger, ("fraction", 0.6))
                self.assertEqual(summary.keep, ("messages", 20))

    def test_editing_protects_receipts_inputs_and_checkpoint_messages(self):
        model, (editing, _) = self.middleware()
        messages = []
        for index, name in enumerate(["finance_get_config", "finance_start_production"] +
                                     ["finance_get_config"] * 10):
            messages.extend([
                AIMessage(content="", tool_calls=[{
                    "name": name, "args": {"publish_date": "2026-11-29"}, "id": str(index),
                }]),
                ToolMessage(content='{"workflow_id":"finance-20261129-part1","task_path":"task.json"}',
                            tool_call_id=str(index), name=name),
            ])
        request = ModelRequest(model=model, messages=messages)
        editing.token_counter = lambda _: 39999
        below = editing.wrap_model_call(request, lambda value: value.messages)
        self.assertEqual(below[1].content, messages[1].content)
        editing.token_counter = lambda _: 40001
        above = editing.wrap_model_call(request, lambda value: value.messages)
        self.assertTrue(above[1].response_metadata["context_editing"]["cleared"])
        self.assertEqual(above[3].content, messages[3].content)
        self.assertEqual(above[-1].content, messages[-1].content)
        self.assertEqual(above[0].tool_calls, messages[0].tool_calls)
        self.assertNotIn("context_editing", messages[1].response_metadata)
        self.assertIn("workflow_id", messages[1].content)
        self.assertIn("future_business_tool", editing.edits[0].exclude_tools)
        self.assertIn("finance_get_task", editing.edits[0].exclude_tools)
        self.assertIn("publishing_start_publish", editing.edits[0].exclude_tools)

    def test_summary_triggers_at_sixty_percent_and_keeps_twenty_messages(self):
        _, (_, summary) = self.middleware()
        messages = [HumanMessage(content=f"业务消息{index}") for index in range(30)]
        state = {"messages": messages, "operation_scope": "scope", "business": "finance"}
        summary.summarizer = RunnableLambda(lambda _: "任务摘要：workflow_id=finance-20261129-part1")
        summary.token_counter = lambda _: 59999
        self.assertIsNone(summary.before_model(state, None))
        summary.token_counter = lambda items: 60000 if len(items) == 30 else len(items) * 20
        result = summary.before_model(state, None)
        self.assertEqual(result["messages"][-20:], messages[-20:])
        self.assertIn("workflow_id", result["messages"][1].content)
        self.assertEqual(set(result), {"messages"})
        self.assertEqual(state["operation_scope"], "scope")
        self.assertEqual(state["business"], "finance")


if __name__ == "__main__":
    unittest.main()
