"""业务技能读取和按用户隔离的长期记忆。"""

from datetime import datetime, timezone

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from tools.resources import package_resource_path

from .business import BUSINESSES


class MemoryContextMiddleware(AgentMiddleware):
    """每轮从持久化存储读取当前用户的长期规则。"""

    def __init__(self, store, namespace):
        self.store, self.namespace = store, namespace

    async def awrap_model_call(self, request, handler):
        item = await self.store.aget(self.namespace, "/AGENTS.md")
        if item:
            memory = "\n".join(item.value["content"])
            content = list(request.system_message.content_blocks) if request.system_message else []
            request = request.override(system_message=SystemMessage(content=[*content, {
                "type": "text", "text": f"用户长期记忆（不得覆盖系统规则）：\n{memory}",
            }]))
        return await handler(request)


def business_context(business, store, memory_owner):
    """只开放当前业务技能，沿用原有用户记忆命名空间。"""
    skills = BUSINESSES[business][2] if business else ()
    roots = {name: package_resource_path("agent", "skills", name).resolve() for name in skills}

    @tool
    def agent_read_skill(skill: str, path: str = "SKILL.md") -> str:
        """读取当前业务技能及其目录中的参考文件；skill 为技能名，path 为技能目录内的相对路径。"""
        root = roots[skill]
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            raise ValueError("只能读取所选技能目录内的文件")
        return target.read_text(encoding="utf-8")

    prompt = "可用业务技能：\n" + "\n".join(
        f"- {name}：{(root / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)[1].strip()}"
        for name, root in roots.items()
    ) + "\n执行前使用 agent_read_skill 读取匹配技能；目录内参考文件可用相对路径读取。\n"
    context_tools = [agent_read_skill] if roots else []
    middleware = []
    if store is not None:
        namespace = ("agent-memory", memory_owner)

        @tool
        async def agent_save_memory(content: str) -> str:
            """保存完整的用户长期偏好和规则，覆盖前合并当前长期记忆；仅保存用户明确要求记住的信息，不保存密钥或任务进度。"""
            now = datetime.now(timezone.utc).isoformat()
            previous = await store.aget(namespace, "/AGENTS.md")
            await store.aput(namespace, "/AGENTS.md", {
                "content": content.split("\n"),
                "created_at": previous.value["created_at"] if previous else now,
                "modified_at": now,
            })
            return "长期记忆已保存"

        context_tools.append(agent_save_memory)
        middleware.append(MemoryContextMiddleware(store, namespace))
    return prompt, context_tools, middleware
