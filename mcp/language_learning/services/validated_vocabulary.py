"""按词包标识保存和读取校验通过的词表。"""

import json

from workflows.language_learning.errors.exceptions import LanguageLearningError
from workflows.language_learning.infrastructure.languages import normalize_pack_words
from media_factory_mcp.language_learning.services.subject_cutouts import pack_cutout_cache_dir


def save_validated_vocabulary(pack_id: str, topic: str, words: dict) -> None:
    """保存词表校验结果，供裁图和入库复用。"""
    path = pack_cutout_cache_dir(pack_id).parent / "validated-vocabulary.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"topic": topic, "words": words}, ensure_ascii=False, indent=2), encoding="utf-8")


def load_validated_vocabulary(pack_id: str) -> dict:
    """读取同一工作目录中指定词包的已校验词表。"""
    path = pack_cutout_cache_dir(pack_id).parent / "validated-vocabulary.json"
    if not path.is_file():
        raise LanguageLearningError("找不到该词包的已校验词表，请先调用 validate_pack_words")
    vocabulary = json.loads(path.read_text(encoding="utf-8"))
    vocabulary["words"] = normalize_pack_words(vocabulary["words"])
    return vocabulary

