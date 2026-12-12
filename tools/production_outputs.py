"""生产与发布共用的成片完整性筛选。"""


def complete_split_outputs(rows: list[dict], split_kinds: list[str]) -> list[dict]:
    """指定版本优先选整条，标题以 1/2 结尾的旧版必须同时具备两段。"""
    grouped: dict[tuple[str, str, str], dict[int, dict]] = {}
    for row in rows:
        if row["content_kind"] in split_kinds:
            key = (row["source"], row["run_id"], row["content_kind"])
            grouped.setdefault(key, {})[int(row["content_part"])] = row
    selected = set()
    for parts in grouped.values():
        first = parts.get(1)
        if first is None:
            continue
        if first["title"].endswith(" 1/2"):
            if 2 not in parts:
                continue
            selected.add(id(parts[2]))
        selected.add(id(first))
    return [row for row in rows if row["content_kind"] not in split_kinds or id(row) in selected]
