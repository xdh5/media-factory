"""生产期间续期稿件占用，并在失败时归还稿件。"""

import json
from functools import wraps
from pathlib import Path
from threading import Event, Thread

from workflows.finance.parameters import SOURCE_RESERVATION_MINUTES
from .scripts import release_source_script, renew_source_script
from .tasks import save_state


def _return_failed_source(state_path: Path) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if not state.get("reservation"):
        return
    released = release_source_script(aweme_id=str(state["source"]["aweme_id"]), workflow="finance",
                                    reservation_token=str(state["reservation"]["reservation_token"]))
    if not released["used"]:
        for key in ("source", "reservation", "draft_path", "storyboard_context", "material_manifest_path"):
            state.pop(key, None)
        state["stage"] = "reserving"
        save_state(state_path, state)


def _release_on_failure(state_path: Path, work):
    @wraps(work)
    def wrapped(*args, **kwargs):
        stopped = Event()
        def renew():
            while not stopped.wait(300):
                state = json.loads(state_path.read_text(encoding="utf-8"))
                try:
                    result = _renew_source(state)
                except Exception as error:
                    print(f"稿件占用续期失败：{error}", flush=True)
                    return
                if not result["renewed"]:
                    return
        heartbeat = Thread(target=renew, daemon=True)
        heartbeat.start()
        try:
            return work(*args, **kwargs)
        except BaseException:
            _return_failed_source(state_path)
            raise
        finally:
            stopped.set()
            heartbeat.join()
    return wrapped


def _renew_source(state: dict) -> dict:
    return renew_source_script(aweme_id=str(state["source"]["aweme_id"]), workflow="finance",
                               reservation_token=str(state["reservation"]["reservation_token"]),
                               reservation_minutes=SOURCE_RESERVATION_MINUTES)
