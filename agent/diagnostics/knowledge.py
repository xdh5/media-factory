"""使用本机数据库保存完整故障资料并按关键词查找。"""

from contextlib import asynccontextmanager
import hashlib

from langchain_core.tools import ToolException, tool
from langgraph.store.sqlite import AsyncSqliteStore
from langsmith import traceable



DOCUMENTS = ("diagnostic-documents",)


class KnowledgeBase:
    def __init__(self, database):
        self.database = database.with_suffix(".knowledge.sqlite")

    @asynccontextmanager
    async def store(self):
        async with AsyncSqliteStore.from_conn_string(str(self.database)) as store:
            await store.setup()
            yield store

    async def ingest(self, source, text, kind="document", evidence=""):
        if kind == "solution" and not evidence.strip():
            raise ValueError("长期解决方案必须包含人工核验依据")
        if not text.strip():
            raise ValueError("知识内容不能为空")
        identity = hashlib.sha256((source + "\n" + text).encode()).hexdigest()
        async with self.store() as store:
            if not await store.aget(DOCUMENTS, identity):
                await store.aput(DOCUMENTS, identity, {
                    "source": source, "kind": kind, "evidence": evidence, "content": text,
                }, index=False)
        return identity

    @traceable(name="故障资料关键词查找", run_type="retriever")
    async def search(self, query, k=5):
        import jieba
        terms = {term.lower() for term in jieba.cut(query) if len(term.strip()) >= 2}
        matches = []
        async with self.store() as store:
            async for item in self.documents(store):
                content = item.value["content"].lower()
                score = sum(term in content for term in terms)
                if score:
                    matches.append({"id": item.key, **item.value, "score": score})
        return sorted(matches, key=lambda row: (-row["score"], row["id"]))[:k]

    async def documents(self, store):
        offset = 0
        while batch := await store.asearch(DOCUMENTS, limit=100, offset=offset):
            for item in batch:
                yield item
            offset += len(batch)

    async def list_documents(self):
        async with self.store() as store:
            return [{"id": item.key, "created": item.created_at.isoformat(), **{
                key: item.value[key] for key in ("source", "kind", "evidence")
            }} async for item in self.documents(store)]



def diagnostic_search_tool(database):
    @tool
    async def agent_search_diagnostics(query: str) -> list[dict]:
        """用简短故障描述或实际报错检索项目资料，返回匹配完整资料及来源。"""
        try:
            return await KnowledgeBase(database).search(query, k=4)
        except ValueError as exc:
            raise ToolException(f"故障资料检索失败：{exc}") from exc

    agent_search_diagnostics.handle_tool_error = True
    return agent_search_diagnostics
