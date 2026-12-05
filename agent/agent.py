"""通过标准输入输出连接 Codex App Server。"""

import asyncio
import json
import os
import shutil
import sys
from contextlib import suppress
from datetime import datetime

from tools.paths import package_resource_path
from .business import BUSINESSES
from .settings import ROOT

SYSTEM_PROMPT = """用中文完成 Media Factory 任务。先读取匹配的业务技能、MCP 说明与配置，再执行任务。
内容判断、翻译、分镜、标题和生图由宿主完成，MCP 只执行确定的业务操作。
缺少必要信息时向用户提问并结束本轮，等待用户补充。按用户授权执行，不反复确认。
后台任务复用原标识，查询到完成或失败；恢复时先核对实际回执，不重复执行结果不明的副作用。
遵循仓库发布前账号预检规则。按实际结果报告状态、异常与产物。
"""

class CodexAppServer:
    def __init__(self, settings):
        self.settings = settings
        self.pending = {}
        self.events = asyncio.Queue()
        self.sequence = 0

    async def __aenter__(self):
        command = shutil.which(self.settings.codex_command)
        if command is None:
            raise RuntimeError("找不到 Codex，请安装 @openai/codex 或配置 AGENT_CODEX_COMMAND")
        self.process = await asyncio.create_subprocess_exec(
            command, "app-server", "--listen", "stdio://", cwd=ROOT,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=None, env={**os.environ, "PYTHONUTF8": "1"}, limit=16 * 1024 * 1024)
        self.reader = asyncio.create_task(self.read_messages())
        try:
            await self.request("initialize", {"clientInfo": {"name": "media_factory", "version": "0.1.0"},
                                              "capabilities": {"experimentalApi": True}})
            await self.send({"method": "initialized"})
            return self
        except BaseException:
            await self.__aexit__(None, None, None)
            raise

    async def __aexit__(self, *args):
        self.reader.cancel()
        with suppress(asyncio.CancelledError):
            await self.reader
        if self.process.returncode is None:
            self.process.terminate()
        await self.process.wait()

    async def send(self, message):
        self.process.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode())
        await self.process.stdin.drain()

    async def request(self, method, params):
        self.sequence += 1
        identifier = self.sequence
        future = asyncio.get_running_loop().create_future()
        self.pending[identifier] = future
        try:
            await self.send({"id": identifier, "method": method, "params": params})
            return await asyncio.wait_for(future, 180)
        finally:
            self.pending.pop(identifier, None)

    async def read_messages(self):
        try:
            while line := await self.process.stdout.readline():
                message = json.loads(line)
                if "method" not in message and message.get("id") in self.pending:
                    future = self.pending[message["id"]]
                    if not future.done():
                        if "error" in message:
                            future.set_exception(RuntimeError(json.dumps(message["error"], ensure_ascii=False)))
                        else:
                            future.set_result(message.get("result", {}))
                else:
                    await self.events.put(message)
        finally:
            error = RuntimeError("Codex App Server 连接已关闭")
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(error)
            await self.events.put({"method": "connection/closed"})

    async def start_thread(self, business):
        selected = [business] if business else list(BUSINESSES)
        servers = {server for name in selected for server in BUSINESSES[name][1]}
        skills = {skill for name in selected for skill in BUSINESSES[name][2]}
        config = {"mcp_servers": {name: {"enabled": False} for name in ("finance", "analysis", "douyin_research", "hotspots", "language_learning", "anime", "publishing")}}
        config["mcp_servers"].update({name: {
            "enabled": True,
            "command": sys.executable, "args": ["-m", ("media_analysis.mcp.server" if name == "analysis" else "media_factory_mcp.douyin_research.server" if name == "douyin_research" else f"media_factory_mcp.{name}")],
            "cwd": str(ROOT), "tool_timeout_sec": self.settings.run_timeout,
            "env": {"MEDIA_FACTORY_WORKSPACE": str(ROOT), "MEDIA_ANALYSIS_WORKSPACE": str(ROOT / "integrations/media-analysis"), "PYTHONSAFEPATH": "1"},
        } for name in servers})
        instructions = SYSTEM_PROMPT + "\n业务技能路径：\n" + "\n".join(
            str(package_resource_path("agent", "skills", skill, "SKILL.md")) for skill in sorted(skills))
        return await self.request("thread/start", {
            "cwd": str(ROOT), "approvalPolicy": "never", "sandbox": "danger-full-access",
            "model": self.settings.model, "developerInstructions": instructions, "config": config,
        })

    async def run_turn(self, thread_id, text, journal, task_id, state):
        now = datetime.now().astimezone().isoformat()
        result = await self.request("turn/start", {"threadId": thread_id, "input": [
            {"type": "text", "text": f"当前本地时间：{now}\n{text}", "text_elements": []}]})
        turn_id = result["turn"]["id"]
        state.update(status="running", turn_id=turn_id)
        journal.save(task_id, state)
        interrupted = False
        while True:
            current = journal.get(task_id)
            if current.get("pause_requested") and not interrupted:
                await self.request("turn/interrupt", {"threadId": thread_id, "turnId": turn_id})
                interrupted = True
            try:
                message = await asyncio.wait_for(self.events.get(), 0.5)
            except TimeoutError:
                continue
            method, params = message.get("method"), message.get("params", {})
            if method == "connection/closed":
                raise RuntimeError("Codex App Server 连接已关闭，任务可恢复")
            if "id" in message and method:
                # 当前 CLI 不承接交互式审批，拒绝请求并让模型报告所需人工步骤。
                await self.send({"id": message["id"], "error": {"code": -32601, "message": "请在最终回复中说明所需人工操作"}})
                continue
            if params.get("threadId") != thread_id:
                continue
            if method == "item/agentMessage/delta":
                print(params.get("delta", ""), end="", flush=True)
            elif method in {"item/started", "item/completed"}:
                item = params.get("item", {})
                if method == "item/completed" and item.get("type") == "agentMessage":
                    state["last_message"] = item.get("text", "")
                if item.get("type") not in {"agentMessage", "reasoning", "userMessage"}:
                    print(json.dumps({"event": method, "item": item}, ensure_ascii=False), flush=True)
            elif method == "turn/completed" and params["turn"]["id"] == turn_id:
                turn = params["turn"]
                state.update(status=turn["status"], error=turn.get("error"), pause_requested=False)
                journal.save(task_id, state)
                return state
