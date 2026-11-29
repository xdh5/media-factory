"""通过同一 Knowledge MCP 幂等导入有来源的写作案例和方法。"""

import asyncio
import json
from pathlib import Path

from media_factory_mcp.client import ProjectMCP


async def main():
    """核对原文摘录后写库，有限同步并核实可见状态。"""
    root = Path(__file__).resolve().parents[2]
    directory = Path(__file__).resolve().parent
    async with ProjectMCP("media_factory_mcp.knowledge", root) as client:
        async def call(name, **arguments):
            response = await client.call(name, arguments)
            if not response.get("ok"):
                raise RuntimeError(json.dumps(response, ensure_ascii=False))
            return response

        sources, cursor = {}, ""
        while True:
            page = await call("knowledge_list_writing_sources", cursor=cursor)
            sources.update({row["aweme_id"]: row for row in page["records"]})
            cursor = page["next_cursor"]
            if not cursor:
                break
        cases = []
        for selection in json.loads((directory / "writing-case-selections.json").read_text(encoding="utf-8")):
            source = sources[selection["aweme_id"]]
            if source["author_name"] != "@认知觉醒":
                raise ValueError("案例来源作者不匹配")
            excerpt = source["transcript_corrected"][selection["excerpt_start"]:selection["excerpt_end"]]
            if excerpt != selection["excerpt"]:
                raise ValueError("已保存原文与审核摘录不同，请重新核对")
            title = source["caption"].split("#", 1)[0].strip()
            cases.append({"title": title, "content": f"# {title}\n\n## 原文摘录\n\n{excerpt}\n\n## 写作观察与使用边界\n\n{selection['observation']}",
                "metadata": {"business_line": "finance", "stage": "writing", "author": source["author_name"],
                    "source_aweme_id": source["aweme_id"], "source_url": source["aweme_url"],
                    "source_title": source["caption"], "reference_kind": "saved_author_excerpt",
                    "excerpt_start": selection["excerpt_start"], "excerpt_end": selection["excerpt_end"],
                    "document_format": "markdown", "selection_basis": "宿主审核写作表达，不代表事实或传播效果验证"}})
        methods = json.loads((directory / "writing-methods.json").read_text(encoding="utf-8"))
        for base, records in [("writing-cases", cases), ("writing-methods", methods)]:
            await call("knowledge_register_base", knowledge_base=base, profile_name="writing-default")
            for record in records:
                response = await call("knowledge_add", knowledge_base=base, **record)
                print(json.dumps({"知识库": base, "文档": response["document"]["id"],
                                  "重复": response["duplicate"]}, ensure_ascii=False), flush=True)
        for base in ("writing-cases", "writing-methods"):
            for _ in range(20):
                response = await call("knowledge_sync", knowledge_base=base, limit=5)
                if any(job.get("status") == "failed" for job in response["jobs"]):
                    raise RuntimeError(json.dumps(response["jobs"], ensure_ascii=False))
                status = await call("knowledge_index_status", knowledge_base=base)
                print(json.dumps({"知识库": base, "索引状态": status}, ensure_ascii=False), flush=True)
                # 明确检查当前文档任务，不把提交成功当作检索可见。
                tasks = status["counts"]
                if tasks and all(job["status"] == "ready" for job in tasks):
                    break
                await asyncio.sleep(5)
            else:
                raise RuntimeError(f"{base} 尚未全部可见，请继续 knowledge_sync 核实")


if __name__ == "__main__":
    asyncio.run(main())
