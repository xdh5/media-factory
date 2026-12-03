"""Media Factory 的 Codex 会话命令行入口。"""

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path
from filelock import FileLock
from .agent import CodexAppServer
from .business import BUSINESSES
from .journal import TaskJournal
from .settings import AgentSettings


def parser():
    command = argparse.ArgumentParser(description="Media Factory Codex Agent")
    command.add_argument("--database", type=Path, default=AgentSettings.database)
    actions = command.add_subparsers(dest="command", required=True)
    for name in ("run", "resume", "status", "pause"):
        action = actions.add_parser(name)
        action.add_argument("task_id")
        if name in {"run", "resume"}:
            action.add_argument("--run-timeout", type=float, default=1800)
        if name == "run":
            action.add_argument("task")
            action.add_argument("--business", choices=BUSINESSES)
        if name == "resume":
            action.add_argument("--response", help="补充的用户消息")
    return command


async def execute_command(arguments):
    settings = AgentSettings(database=arguments.database.resolve(),
                             run_timeout=getattr(arguments, "run_timeout", 1800))
    if settings.run_timeout <= 0:
        raise ValueError("执行超时必须大于零")
    settings.database.parent.mkdir(parents=True, exist_ok=True)
    journal = TaskJournal(settings.database)
    try:
        state = journal.get(arguments.task_id)
        if arguments.command != "run" and state is None:
            raise ValueError("未找到 Codex 任务；旧版检查点需新建任务")
        if arguments.command == "status":
            return state
        if arguments.command == "pause":
            state["pause_requested"] = True
            journal.save(arguments.task_id, state)
            return {"status": "pause_requested"}
        if arguments.command == "run" and state:
            raise ValueError("任务 ID 已存在，请使用 resume")
        async with CodexAppServer(settings) as server:
            if arguments.command == "run":
                thread = (await server.start_thread(arguments.business))["thread"]
                state = {"thread_id": thread["id"], "business": arguments.business,
                         "status": "created", "pause_requested": False}
                journal.save(arguments.task_id, state)
                text = arguments.task
            else:
                await server.request("thread/resume", {"threadId": state["thread_id"]})
                state["pause_requested"] = False
                journal.save(arguments.task_id, state)
                text = arguments.response or "继续未完成任务，先核对现有业务回执与产物。"
            try:
                return await asyncio.wait_for(server.run_turn(state["thread_id"], text, journal,
                                                              arguments.task_id, state), settings.run_timeout)
            except (TimeoutError, KeyboardInterrupt, asyncio.CancelledError):
                if state.get("turn_id"):
                    await server.request("turn/interrupt", {"threadId": state["thread_id"], "turnId": state["turn_id"]})
                state.update(status="interrupted", pause_requested=False)
                journal.save(arguments.task_id, state)
                return state
            except Exception as exc:
                state.update(status="failed", error=str(exc))
                journal.save(arguments.task_id, state)
                raise
    finally:
        journal.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    arguments = parser().parse_args()
    arguments.database = arguments.database.resolve()
    arguments.database.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(arguments.database) + "." + hashlib.sha256(arguments.task_id.encode()).hexdigest() + ".lock"
    try:
        if arguments.command in {"status", "pause"}:
            result = asyncio.run(execute_command(arguments))
        else:
            with FileLock(lock_path, timeout=0):
                result = asyncio.run(execute_command(arguments))
        print("\n" + json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"执行失败：{type(exc).__name__}：{exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
