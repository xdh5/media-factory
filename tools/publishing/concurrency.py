"""限制同一工作区的发布并发，并隔离账号与浏览器会话。"""

import time
from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from pathlib import Path

from filelock import FileLock, Timeout
from publishing.platforms import resolve_platform

MAX_CONCURRENT_PUBLICATIONS = 4
LOCK_ROOT = Path("cache") / "publishing" / "target-locks"


def publication_lock(key: str) -> FileLock:
    LOCK_ROOT.mkdir(parents=True, exist_ok=True)
    filename = sha256(key.encode()).hexdigest()
    return FileLock(LOCK_ROOT / f"{filename}.lock")


def browser_lock_key(account_ref: str, platform: str) -> str:
    return f"browser:{account_ref}:{resolve_platform(platform).partition_name}"


def publication_lock_keys(route: dict) -> tuple[str, ...]:
    """使用同一登录分区的发布目标共用锁。"""
    platform = route["platform"]
    if route["connector"] == "media-publisher":
        return (browser_lock_key(route["account_ref"], platform),
                f"account:{resolve_platform(platform).partition_name}:{route['platform_account_id']}")
    return (f"account:{platform}:{route['platform_account_id']}",)


@contextmanager
def publication_slot(keys: tuple[str, ...]):
    LOCK_ROOT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as locks:
        for key in sorted(keys):
            locks.enter_context(publication_lock(key))
        while True:
            for index in range(MAX_CONCURRENT_PUBLICATIONS):
                slot = FileLock(LOCK_ROOT / f"slot-{index}.lock")
                try:
                    slot.acquire(timeout=0)
                except Timeout:
                    continue
                locks.callback(slot.release)
                yield
                return
            time.sleep(0.1)


def run_by_platform(platforms: list[str], dispatch):
    """每个登录分区按原顺序执行，不同平台轮流占用并发名额。"""
    queues = defaultdict(deque)
    for index, platform in enumerate(platforms):
        spec = resolve_platform(platform)
        queues[spec.partition_name or spec.code].append(index)

    # 每个平台只派发队首一项，完成后排到其他待发平台之后。
    waiting = deque(queues)
    active = {}
    failure = None
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_PUBLICATIONS) as pool:
        while waiting or active:
            while waiting and failure is None and len(active) < MAX_CONCURRENT_PUBLICATIONS:
                platform = waiting.popleft()
                active[pool.submit(dispatch, queues[platform].popleft())] = platform
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in done:
                platform = active.pop(future)
                if future.exception() is not None:
                    # 停止派发新任务，收齐其他已在执行的请求回执。
                    failure = failure or future.exception()
                    continue
                yield future.result()
                if queues[platform]:
                    waiting.append(platform)
            if failure and not active:
                raise failure
