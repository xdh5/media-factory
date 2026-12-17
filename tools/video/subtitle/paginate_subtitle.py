"""按标点和中文词边界划分单行字幕，保持原台词时间范围。"""

import math
import re
import unicodedata

import jieba
from fontTools.unicodedata.Mirrored import MIRRORED

from ._errors import InvalidParameterError

DEFAULT_SUBTITLE_PAGE_LENGTH = 15


# 使用 Unicode 镜像表中的括号配对，再补充引号和竖排形式。
_PAIRS = {
    chr(left): chr(right)
    for left, right in MIRRORED.items()
    if unicodedata.category(chr(left)) == 'Ps' and unicodedata.category(chr(right)) == 'Pe'
}
_PAIRS.update({
    '“': '”', '‘': '’', '«': '»', '‹': '›', '„': '“', '‚': '‘', '〝': '〞',
    '"': '"', "'": "'", '＂': '＂', '＇': '＇',
    '︵': '︶', '︷': '︸', '︹': '︺', '︻': '︼', '︽': '︾', '︿': '﹀',
    '﹁': '﹂', '﹃': '﹄', '﹇': '﹈',
})
_PAIR_SYMBOLS = set(_PAIRS) | set(_PAIRS.values())


def _clean_edges(text: str) -> str:
    while text and (text[0].isspace() or (
        unicodedata.category(text[0]).startswith('P') and text[0] not in _PAIR_SYMBOLS
    )):
        text = text[1:]
    while text and (text[-1].isspace() or (
        unicodedata.category(text[-1]).startswith('P') and text[-1] not in _PAIR_SYMBOLS
    )):
        text = text[:-1]
    return text


def _scan_subtitle(text: str) -> tuple[list[int], list[tuple[int, int]]]:
    """识别正文标点和成对符号的起止位置。"""
    protected = {index for match in re.finditer(
        r'https?://\S+|[A-Za-z0-9]+(?:[.:/@_-][A-Za-z0-9]+)+|\d{1,3}(?:,\d{3})+(?!\d)', text
    ) for index in range(match.start(), match.end())}
    stack = []
    punctuation = []
    pairs = []
    for index, char in enumerate(text):
        if index in protected or (
            char in {"'", '’', '＇'} and 0 < index < len(text) - 1
            and text[index - 1].isascii() and text[index - 1].isalnum()
            and text[index + 1].isascii() and text[index + 1].isalnum()
        ):
            continue
        if stack and char == stack[-1][0]:
            _, left = stack.pop()
            pairs.append((left, index))
        elif char in _PAIRS and _PAIRS[char] in text[index + 1:]:
            stack.append((_PAIRS[char], index))
        elif not stack and unicodedata.category(char).startswith('P') and char != '、':
            punctuation.append(index)
    return punctuation, pairs


def _subtitle_text_and_boundaries(text: str, max_characters: int) -> tuple[str, list[int], set[int]]:
    """只从字幕中去掉超长成对内容的外侧符号。"""
    punctuation, pairs = _scan_subtitle(text)
    removed = {edge for left, right in pairs if right - left + 1 > max_characters
               for edge in (left, right)}
    if removed:
        text = ''.join(char for i, char in enumerate(text) if i not in removed)
        punctuation, pairs = _scan_subtitle(text)
    locked = {index for left, right in pairs for index in range(left + 1, right + 1)}
    return text, punctuation, locked


def _sentence_spans(text: str, punctuation: list[int]) -> list[tuple[int, int]]:
    """连续标点合并为一个断点，标点保留在前一段原文中。"""
    spans = []
    start = 0
    positions = set(punctuation)
    for index in punctuation:
        end = index + 1
        if end not in positions and _clean_edges(text[start:end]):
            spans.append((start, end))
            start = end
    if _clean_edges(text[start:]):
        spans.append((start, len(text)))
    return spans


def _valid_pages(text: str, parts: list[str], punctuation: list[int], locked: set[int], max_characters: int) -> bool:
    if (not isinstance(parts, list) or not all(isinstance(part, str) and
            0 < len(_clean_edges(part)) <= max_characters for part in parts)
            or "".join(parts) != text):
        return False
    offset = 0
    breaks = set()
    for part in parts[:-1]:
        offset += len(part)
        breaks.add(offset)
    required_breaks = {end for _, end in _sentence_spans(text, punctuation)[:-1]}
    return not breaks & locked and required_breaks <= breaks


def validate_subtitle_pages(
    lines: list[str], pages: dict, *, max_characters: int = DEFAULT_SUBTITLE_PAGE_LENGTH,
) -> None:
    """宿主按正文非空行号提交语义分屏，保留原文和标点。"""
    if not isinstance(pages, dict):
        raise InvalidParameterError("subtitle_pages", "字幕分屏须为按正文行号索引的对象")
    if max_characters < 1:
        raise InvalidParameterError("max_characters", "每屏最大字符数须大于零")
    for index, line in enumerate(lines, 1):
        text, punctuation, locked = _subtitle_text_and_boundaries(line.strip(), max_characters)
        if not _valid_pages(text, pages.get(str(index), [text]), punctuation, locked, max_characters):
            raise InvalidParameterError(
                "subtitle_pages",
                f"正文第{index}行请重新填写字幕分屏。按分隔标点换屏，"
                f"超长成对内容只去掉两边的符号，每屏最多{max_characters}字符",
            )


def paginate_subtitle(
    text: str, start: float, end: float, parts: list[str] | None = None, *,
    max_characters: int = DEFAULT_SUBTITLE_PAGE_LENGTH,
) -> list[dict]:
    """按定稿语义分屏分配时间，未标注的旧稿按标点和词边界拆分。"""
    if max_characters < 1:
        raise InvalidParameterError("max_characters", "每屏最大字符数须大于零")
    pages = []
    text, punctuation, locked = _subtitle_text_and_boundaries(text, max_characters)
    if parts and _valid_pages(text, parts, punctuation, locked, max_characters):
        cursor = 0
        for part in parts:
            left = cursor
            cursor += len(part)
            pages.append({"text": _clean_edges(part), "start": start + (end - start) * left / len(text),
                          "end": start + (end - start) * cursor / len(text)})
        return pages
    for left, right in _sentence_spans(text, punctuation):
        value = text[left:right]
        boundaries = {0, len(value)}
        offset = 0
        for token in jieba.cut(value, HMM=False):
            offset += len(token)
            boundaries.add(offset)
        cursor = 0
        while cursor < len(value):
            remaining = len(_clean_edges(value[cursor:]))
            if remaining <= max_characters:
                cut = len(value)
            else:
                target = remaining / math.ceil(remaining / max_characters)
                candidates = [point for point in boundaries if cursor < point <= cursor + max_characters
                              and left + point not in locked and _clean_edges(value[cursor:point])]
                if candidates:
                    cut = min(candidates, key=lambda point: abs(point - cursor - target))
                else:
                    cut = min(cursor + max_characters, len(value))
                    while cut > cursor and left + cut in locked:
                        cut -= 1
            displayed = _clean_edges(value[cursor:cut])
            if displayed:
                pages.append({'text': displayed, 'start': start + (end - start) * (left + cursor) / len(text),
                              'end': start + (end - start) * (left + cut) / len(text)})
            cursor = cut
    return pages
