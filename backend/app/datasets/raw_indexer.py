import asyncio
import hashlib
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import settings
from backend.app.database.models.dataset import DatasetMetadataModel, DatasetModel, DatasetStatus
from backend.app.datasets.inspector import DatasetInspector
from backend.app.logging_config import logger

_index_lock = asyncio.Lock()


def _file_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


async def index_raw_dataset_files(db: AsyncSession) -> int:
    raw_dir = settings.STORAGE_ROOT / "raw"
    if not raw_dir.is_dir():
        return 0
    raw_root = raw_dir.resolve()

    async with _index_lock:
        registered_result = await db.execute(select(DatasetModel.file_path))
        registered_paths = {
            os.path.normcase(os.path.abspath(file_path))
            for file_path in registered_result.scalars()
        }
        inspection_cache: Dict[str, Tuple[Optional[Dict[str, Any]], Optional[str]]] = {}
        datasets = []
        metadata_by_dataset = []

        for file_path in sorted(raw_dir.rglob("*")):
            if not file_path.is_file() or file_path.suffix.lower() != ".csv":
                continue

            resolved_path = file_path.resolve()
            try:
                relative_path = resolved_path.relative_to(raw_root)
            except ValueError:
                logger.warning("Skipping raw dataset outside storage root: %s", resolved_path)
                continue
            normalized_path = os.path.normcase(os.path.abspath(str(resolved_path)))
            if normalized_path in registered_paths:
                continue

            try:
                file_size_bytes = resolved_path.stat().st_size
                file_hash = _file_sha256(resolved_path)
            except OSError as exc:
                logger.warning("Could not read raw dataset %s: %s", resolved_path, exc)
                continue

            if file_hash not in inspection_cache:
                try:
                    inspection_cache[file_hash] = (
                        DatasetInspector.inspect_file(str(resolved_path)),
                        None,
                    )
                except (OSError, ValueError, OverflowError) as exc:
                    logger.warning("Could not inspect raw dataset %s: %s", resolved_path, exc)
                    inspection_cache[file_hash] = (None, str(exc))

            inspection, inspection_error = inspection_cache[file_hash]
            dataset = DatasetModel(
                name=resolved_path.stem,
                description="Discovered in the local raw data directory.",
                file_path=str(resolved_path),
                file_size_mb=round(file_size_bytes / (1024 * 1024), 2),
                format="csv",
                row_count=inspection["row_count"] if inspection else 0,
                feature_count=inspection["feature_count"] if inspection else 0,
                status=DatasetStatus.READY if inspection else DatasetStatus.FAILED,
                target_column=inspection["target_column"] if inspection else None,
                source_type="local_raw",
                provenance={
                    "source": "local_raw_directory",
                    "original_filename": resolved_path.name,
                    "relative_path": relative_path.as_posix(),
                    "sha256": file_hash,
                    **({"inspection_error": inspection_error} if inspection_error else {}),
                },
            )
            datasets.append(dataset)
            registered_paths.add(normalized_path)
            if inspection:
                metadata_by_dataset.append((dataset, inspection))

        if not datasets:
            return 0

        db.add_all(datasets)
        await db.flush()
        db.add_all(
            [
                DatasetMetadataModel(
                    dataset_id=dataset.id,
                    column_names=inspection["column_names"],
                    column_types=inspection["column_types"],
                    summary_statistics=inspection["summary_statistics"],
                    class_distribution=inspection["class_distribution"],
                    missing_values_count=inspection["missing_values_count"],
                    infinite_values_count=inspection["infinite_values_count"],
                    duplicate_count=inspection["duplicate_count"],
                    duplicate_percentage=inspection["duplicate_percentage"],
                    attack_coverage=inspection["attack_coverage"],
                    quality_score=inspection["quality_score"],
                )
                for dataset, inspection in metadata_by_dataset
            ]
        )
        await db.commit()
        return len(datasets)
