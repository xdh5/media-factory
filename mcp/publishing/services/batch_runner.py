"""通用发布后台执行器。"""

import json
import os
from contextlib import ExitStack
from pathlib import Path
import sys
import time
from .batch_jobs import account_batch_lock, write_batch
from .publications import iter_prepared_publications


def run_batch(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    os.environ["MEDIA_PUBLISHER_INTERACTION_PATH"] = str(path.with_suffix(".interaction.json"))
    request = data["request"]
    started = time.monotonic()

    def progress(message):
        data["progress"] = message
        if data.get("all_accounts_ready"):
            data["current_request"] = min(len(data["completed_requests"]) + 1, len(request["publications"]))
        write_batch(path,data)

    try:
        with ExitStack() as locks:
            for group in request["account_groups"]:
                locks.enter_context(account_batch_lock(group,wait=True))
            data.update(status="running",error=None)
            def ready():
                data["all_accounts_ready"] = True
            def received(index, result):
                data["current_request"] = index + 1
                data["results"].append({"request_index": index, "result": result})
                data["published_count"] += sum(row["publish_mode"] == "immediate" for row in result["published"])
                data["scheduled_count"] += sum(row["publish_mode"] == "scheduled" for row in result["published"])
                write_batch(path, data)

            for index, result, saved in iter_prepared_publications(request, progress, ready, received):
                if result.get("skipped"):
                    data["skipped_count"] += 1
                data["saved_records"].extend(saved)
                data["saved_count"] = len(data["saved_records"])
                if result["failed"]:
                    data["error"] = {"message":"部分内容发布失败","details":result["failed"]}
                data["completed_requests"].append(index)
                write_batch(path,data)
            data.update(status="failed" if data["error"] else "succeeded",progress=None)
    except Exception as error:
        details = getattr(error,"details",{})
        data.update(status="needs_login" if details.get("login_required") else "failed",
                    error={"type":type(error).__name__,"message":str(error),"details":details})
        if details.get("all_accounts_ready") is False:
            data["all_accounts_ready"] = False
    finally:
        data["duration_seconds"] = round(time.monotonic()-started,3)
        write_batch(path,data)


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    with path.with_suffix(".stdout.log").open("a",encoding="utf-8") as output, path.with_suffix(".log").open("a",encoding="utf-8") as error:
        sys.stdout,sys.stderr = output,error
        run_batch(path)
