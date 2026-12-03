from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
import os
from pathlib import Path
import threading
from typing import Callable

from .config import SUPPORTED_IMAGE_EXTENSIONS, WatermarkConfig
from .watermark import load_watermark, process_single_file

ProgressCallback = Callable[[int, int, Path], None]


@dataclass(frozen=True)
class FileError:
    file_path: Path
    error: str


@dataclass
class BatchResult:
    total: int
    processed: int
    output_dir: Path
    errors: list[FileError] = field(default_factory=list)
    cancelled: bool = False


def suggest_output_dir(input_dir: Path) -> Path:
    """Gera o caminho sugerido para a nova pasta ao lado da pasta de origem."""
    resolved = input_dir.resolve()
    return resolved.parent / f"{resolved.name}_com_marca_dagua"


def _is_subpath(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def validate_paths(
    watermark_path: Path,
    input_dir: Path,
    output_dir: Path,
    include_subfolders: bool = False,
) -> None:
    """Valida caminhos de entrada e saída para evitar sobrescrita dos originais."""
    if not watermark_path.exists() or not watermark_path.is_file():
        raise ValueError("Selecione um arquivo de marca d'água válido.")

    if not input_dir.exists() or not input_dir.is_dir():
        raise ValueError("Selecione uma pasta de fotos válida.")

    resolved_input = input_dir.resolve()
    resolved_output = output_dir.resolve()

    if resolved_input == resolved_output:
        raise ValueError(
            "A pasta de destino não pode ser igual à pasta de origem para proteger as fotos originais."
        )

    if include_subfolders and _is_subpath(resolved_output, resolved_input):
        raise ValueError(
            "Com subpastas ativadas, a pasta de destino não pode ficar dentro da pasta de origem."
        )


def collect_images(
    input_dir: Path,
    include_subfolders: bool = False,
    excluded_files: set[Path] | None = None,
) -> list[Path]:
    """Lista todas as imagens suportadas na pasta de origem."""
    excluded = {p.resolve() for p in (excluded_files or set())}
    iterator = input_dir.rglob("*") if include_subfolders else input_dir.iterdir()

    images: list[Path] = []
    for item in iterator:
        if not item.is_file():
            continue
        if item.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
            continue
        if item.resolve() in excluded:
            continue
        images.append(item)

    images.sort()
    return images


def process_batch(
    watermark_path: Path,
    input_dir: Path,
    output_dir: Path,
    config: WatermarkConfig,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    max_workers: int | None = None,
) -> BatchResult:
    """Aplica a marca d'água em lote em todas as imagens da pasta de origem."""
    validate_paths(
        watermark_path=watermark_path,
        input_dir=input_dir,
        output_dir=output_dir,
        include_subfolders=config.include_subfolders,
    )

    watermark_rgba = load_watermark(watermark_path)
    images = collect_images(
        input_dir=input_dir,
        include_subfolders=config.include_subfolders,
        excluded_files={watermark_path},
    )

    result = BatchResult(total=len(images), processed=0, output_dir=output_dir)
    if not images:
        return result

    output_dir.mkdir(parents=True, exist_ok=True)
    resolved_input = input_dir.resolve()

    # Pillow libera o GIL em operações pesadas de imagem; threads reduzem overhead no Windows.
    worker_count = max_workers or min(8, max(2, (os.cpu_count() or 4)))

    def _run_one(source_path: Path) -> Path:
        if cancel_event is not None and cancel_event.is_set():
            return source_path
        relative_path = source_path.resolve().relative_to(resolved_input)
        destination_path = output_dir / relative_path
        process_single_file(source_path, destination_path, watermark_rgba, config)
        return source_path

    completed = 0
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        future_to_path = {executor.submit(_run_one, img): img for img in images}

        for future in as_completed(future_to_path):
            source_path = future_to_path[future]

            if cancel_event is not None and cancel_event.is_set():
                result.cancelled = True
                for pending in future_to_path:
                    pending.cancel()
                break

            completed += 1
            try:
                future.result()
                result.processed += 1
            except Exception as exc:
                result.errors.append(FileError(file_path=source_path, error=str(exc)))

            if progress_callback is not None:
                progress_callback(completed, result.total, source_path)

    return result
