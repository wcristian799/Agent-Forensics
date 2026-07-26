from __future__ import annotations

import shutil
import tarfile
import tempfile
from pathlib import Path

from .integrity import verify_integrity, write_integrity_manifest
from .schema import validate_trace
from .storage import TraceBundle
from .workspace import safe_extract

TRACE_ARCHIVE_SUFFIXES = (".aftrace", ".aftrace.tar.gz", ".tar.gz")


def pack_trace(trace: str | Path, output: str | Path) -> Path:
    bundle = TraceBundle(trace)
    validation = validate_trace(bundle.path, strict=True)
    if not validation.valid:
        details = "; ".join(issue.message for issue in validation.issues if issue.level == "error")
        raise ValueError(f"Cannot pack invalid trace: {details}")
    write_integrity_manifest(bundle.path)
    output_path = Path(output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path == bundle.path or bundle.path in output_path.parents:
        raise ValueError("Output archive must be outside the trace directory")
    temp = output_path.with_name(output_path.name + ".tmp")
    with tarfile.open(temp, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        archive.add(bundle.path, arcname=bundle.load_manifest().trace_id, recursive=True)
    temp.replace(output_path)
    return output_path


def unpack_trace(archive: str | Path, store: str | Path, *, overwrite: bool = False) -> TraceBundle:
    archive_path = Path(archive).resolve()
    store_path = Path(store).resolve()
    store_path.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="af-unpack-") as temp:
        stage = Path(temp)
        safe_extract(archive_path, stage)
        roots = [path for path in stage.iterdir() if path.is_dir()]
        if len(roots) != 1 or not (roots[0] / "manifest.json").is_file():
            raise ValueError("Trace archive must contain exactly one trace directory")
        source = roots[0]
        validation = validate_trace(source, strict=True)
        if not validation.valid:
            raise ValueError("Trace archive failed schema validation")
        integrity = verify_integrity(source, allow_untracked=False)
        if not integrity.valid:
            raise ValueError(f"Trace archive failed integrity verification: {integrity.to_dict()}")
        trace_id = TraceBundle(source).load_manifest().trace_id
        destination = store_path / trace_id
        if destination.exists():
            if not overwrite:
                raise FileExistsError(destination)
            shutil.rmtree(destination)
        shutil.copytree(source, destination)
    return TraceBundle(destination)
