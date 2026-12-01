"""通过标准 Knowledge MCP 导入本地核对的完整案例与有来源的方法。"""

import argparse
import asyncio
import json
from pathlib import Path

from media_factory_mcp.client import ProjectMCP


async def main(cases_manifest: Path | None):
    """按来源标识更新完整案例，提交索引并确认检索可见。"""
    root = Path(__file__).resolve().parents[2]
    directory = Path(__file__).resolve().parent
    async with ProjectMCP("media_factory_mcp.knowledge", root) as client:
        async def call(name, **arguments):
            response = await client.call(name, arguments, read_timeout_seconds=180)
            if not response.get("ok"):
                raise RuntimeError(json.dumps(response, ensure_ascii=False))
            return response

        methods = json.loads((directory / "writing-methods.json").read_text(encoding="utf-8"))
        collections = [("writing-methods", methods, "writing-methods-default")]
        if cases_manifest is not None:
            cases = json.loads(cases_manifest.read_text(encoding="utf-8"))
            collections.insert(0, ("writing-cases", cases, "writing-default"))
        for base, records, profile_name in collections:
            await call("knowledge_register_base", knowledge_base=base, profile_name=profile_name)
            existing, cursor = {}, ""
            while True:
                page = await call("knowledge_list", knowledge_base=base, cursor=cursor, limit=100)
                for record in page["documents"]:
                    identity = record["metadata"].get("source_aweme_id")
                    if identity:
                        existing[identity] = record
                cursor = page["next_cursor"]
                if not cursor:
                    break
            for record in records:
                source = existing.get(record["metadata"].get("source_aweme_id"))
                if source is not None:
                    if (source["title"], source["content"], source["metadata"]) == (record["title"], record["content"], record["metadata"]):
                        continue
                    response = await call("knowledge_update", knowledge_base=base,
                                          document_id=source["id"], expected_revision=source["revision"], **record)
                else:
                    response = await call("knowledge_add", knowledge_base=base, **record)
                print(json.dumps({"知识库": base, "文档": response["document"]["id"]}, ensure_ascii=False), flush=True)
        for base, _, _ in collections:
            for _ in range(120):
                response = await call("knowledge_sync", knowledge_base=base, limit=20)
                if any(job.get("status") == "failed" for job in response["jobs"]):
                    raise RuntimeError(json.dumps(response["jobs"], ensure_ascii=False))
                status = response["status"]
                print(json.dumps({"知识库": base, "状态": status["counts"]}, ensure_ascii=False), flush=True)
                if status["counts"] and all(job["status"] == "ready" for job in status["counts"]):
                    break
                await asyncio.sleep(5)
            else:
                raise RuntimeError(f"{base} 索引尚未全部可见，请继续同步")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="导入完整写作案例与方法")
    parser.add_argument("--cases-manifest", type=Path, help="本地忽略目录中的已核对案例 JSON 数组")
    arguments = parser.parse_args()
    asyncio.run(main(arguments.cases_manifest))
