"""按主体框裁切并验收词包图片。"""

from typing import Annotated

from pydantic import Field

from media_factory_mcp.language_learning.services.validated_vocabulary import load_validated_vocabulary
from media_factory_mcp.language_learning.tools.schemas import PackId, PackSubjectSheetResult, SubjectSheetPath, VisualLayout
from media_factory_mcp.language_learning.services.prompt_service import build_sheet_validation_prompt
from media_factory_mcp.language_learning.services.subject_cutouts import validate_subject_sheet
from mcp.types import ToolAnnotations
from workflows.language_learning.errors.mapping import _map_error
from media_factory_mcp.language_learning.services.subject_cutouts import pack_cutout_cache_dir
from ..server import mcp


@mcp.tool(annotations=ToolAnnotations(openWorldHint=True))
def language_learning_crop_pack_subjects(
    pack_id: PackId,
    subject_sheet_path: SubjectSheetPath,
    visual_layout: Annotated[VisualLayout, Field(description="宿主按定位提示词确定的十个主体框及定位说明")],
) -> PackSubjectSheetResult:
    """按宿主提供的主体框裁切透明 PNG，返回切图、验收图和验收提示词。"""
    try:
        load_validated_vocabulary(pack_id)
        result = validate_subject_sheet(
            subject_sheet_path,
            visual_layout.model_dump(mode="json"),
            pack_cutout_cache_dir(pack_id),
        )
        return PackSubjectSheetResult(
            **result,
            review_prompt=build_sheet_validation_prompt(),
            next_tool="language_learning_commit_pack" if result["valid"] else "language_learning_crop_pack_subjects",
        )
    except Exception as exc:
        raise _map_error(exc) from exc

