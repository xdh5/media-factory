"""Codex App Server 配置。"""

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv
from media_factory_mcp.infrastructure.paths import PROJECT_DATA_ROOT, PROJECT_ROOT as ROOT

load_dotenv(ROOT / ".env")

@dataclass
class AgentSettings:
    database: Path = PROJECT_DATA_ROOT / "agent" / "checkpoints.sqlite"
    run_timeout: float = 1800
    codex_command: str = os.getenv("AGENT_CODEX_COMMAND", "codex")
    model: str | None = os.getenv("AGENT_CODEX_MODEL") or None
