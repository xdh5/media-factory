"""提交图片验收结论并将词包入库。"""

from pathlib import Path
from typing import Annotated

from pydantic import Field

from media_factory_mcp.language_learning.services.packs import commit_language_learning_pack
from media_factory_mcp.language_learning.services.validated_vocabulary import load_validated_vocabulary
from media_factory_mcp.language_learning.tools.schemas import PackCommitResult, PackId, SubjectSheetPath, SubjectSheetReview
from media_factory_mcp.language_learning.services.subject_cutouts import approved_subject_cutout_paths, review_subject_sheet
from mcp.types import ToolAnnotations
from media_factory_mcp.infrastructure.r2_files import upload_file
from workflows.language_learning.errors.exceptions import LanguageLearningError
from workflows.language_learning.errors.mapping import _map_error
from media_factory_mcp.language_learning.services.subject_cutouts import pack_cutout_cache_dir
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def language_learning_commit_pack(
    pack_id: PackId,
    subject_sheet_path: SubjectSheetPath,
    review: Annotated[
        SubjectSheetReview,
        Field(description="宿主查看 crop_pack_subjects 返回的实际切图验收图后给出的结论"),
    ],
) -> PackCommitResult:
    """提交图片验收结论；通过后上传十张主体图并将已校验词表入库。"""
    try:
        vocabulary = load_validated_vocabulary(pack_id)
        path = Path(subject_sheet_path).resolve()
        if not path.is_file() or path.suffix.lower() != ".png":
            raise LanguageLearningError(f"subject_sheet_path 必须是存在的透明 PNG：{path}")
        inspection = review_subject_sheet(path, pack_cutout_cache_dir(pack_id), review.model_dump(mode="json"))
        if not inspection["approved"]:
            return PackCommitResult(
                status="needs_revision",
                review=inspection,
                pack=None,
                next_tool="language_learning_crop_pack_subjects",
            )
        paths = approved_subject_cutout_paths(path, pack_cutout_cache_dir(pack_id))
        urls = [
            upload_file(
                cutout,
                f"language-learning-packs/{pack_id}/subjects/{index:02d}.png",
                content_type="image/png",
            )["url"]
            for index, cutout in enumerate(paths, 1)
        ]
        pack = commit_language_learning_pack({
            "pack_id": pack_id,
            "topic": vocabulary["topic"],
            "words": vocabulary["words"],
            "image_urls": urls,
        })
        return PackCommitResult(
            status="committed",
            review=inspection,
            pack=pack,
            next_tool="language_learning_get_pack_deduplication",
        )
    except Exception as exc:
        raise _map_error(exc) from exc

