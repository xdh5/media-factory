"""按标点和中文词边界划分单行字幕，保持原台词时间范围。"""

import math
import re
import unicodedata

import jieba

from workflows.finance.errors.exceptions import WorkflowStepError
from workflows.finance.parameters import SUBTITLE_PAGE_LENGTH


def _clean_edges(text: str) -> str:
    while text and (text[0].isspace() or unicodedata.category(text[0]).startswith('P')):
        text = text[1:]
    while text and (text[-1].isspace() or unicodedata.category(text[-1]).startswith('P')):
        text = text[:-1]
    return text


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    pairs = {'“': '”', '‘': '’', '「': '」', '『': '』', '（': '）', '(': ')', '《': '》', '【': '】', '"': '"'}
    protected = {index for match in re.finditer(r'https?://\S+|[A-Za-z0-9]+(?:[.:/@_-][A-Za-z0-9]+)+', text) for index in range(match.start(), match.end())}
    stack = []
    spans = []
    start = 0
    for index, char in enumerate(text):
        if stack and char == stack[-1]:
            stack.pop()
        elif char in pairs and pairs[char] in text[index + 1:]:
            stack.append(pairs[char])
        elif not stack and index not in protected and unicodedata.category(char).startswith('P') and char != '、':
            spans.append((start, index))
            start = index + 1
    spans.append((start, len(text)))
    return spans


def validate_subtitle_pages(lines: list[str], pages: dict) -> None:
    """宿主按正文非空行号提交语义分屏，保留原文和标点。"""
    if not isinstance(pages, dict):
        raise WorkflowStepError("subtitle_pages 须为按正文行号索引的对象")
    for index, line in enumerate(lines, 1):
        text = line.strip().replace("【", "").replace("】", "")
        parts = pages.get(str(index))
        if parts is None and len(_clean_edges(text)) <= SUBTITLE_PAGE_LENGTH:
            continue
        if (not isinstance(parts, list) or not all(isinstance(p, str) and
                0 < len(_clean_edges(p)) <= SUBTITLE_PAGE_LENGTH for p in parts)
                or "".join(parts) != text):
            raise WorkflowStepError(f"正文第{index}行请按语义填写 subtitle_pages，每屏最多15字，拼接后须与原文一致")


def paginate_subtitle(text: str, start: float, end: float, parts: list[str] | None = None) -> list[dict]:
    """按定稿语义分屏分配时间，未标注的旧稿按标点和词边界拆分。"""
    text = text.replace('【', '').replace('】', '')
    pages = []
    if parts:
        cursor = 0
        for part in parts:
            left = cursor
            cursor += len(part)
            pages.append({"text": _clean_edges(part), "start": start + (end - start) * left / len(text),
                          "end": start + (end - start) * cursor / len(text)})
        return pages
    for left, right in _sentence_spans(text):
        value = text[left:right]
        boundaries = {0, len(value)}
        offset = 0
        for token in jieba.cut(value, HMM=False):
            offset += len(token)
            boundaries.add(offset)
        cursor = 0
        while cursor < len(value):
            remaining = len(value) - cursor
            if remaining <= SUBTITLE_PAGE_LENGTH:
                cut = len(value)
            else:
                target = remaining / math.ceil(remaining / SUBTITLE_PAGE_LENGTH)
                candidates = [point for point in boundaries if cursor < point <= cursor + SUBTITLE_PAGE_LENGTH and _clean_edges(value[cursor:point])]
                cut = min(candidates, key=lambda point: abs(point - cursor - target)) if candidates else cursor + SUBTITLE_PAGE_LENGTH
            displayed = _clean_edges(value[cursor:cut])
            if displayed:
                pages.append({'text': displayed, 'start': start + (end - start) * (left + cursor) / len(text),
                              'end': start + (end - start) * (left + cut) / len(text)})
            cursor = cut
    return pages
