from pathlib import Path
import threading

from PIL import Image
import pytest

from src.core.config import WatermarkConfig
from src.core.processor import (
    collect_images,
    process_batch,
    suggest_output_dir,
    validate_paths,
)


def _save_image(path: Path, size: tuple[int, int] = (200, 150), mode: str = "RGB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    color = (50, 100, 150, 255) if mode == "RGBA" else (50, 100, 150)
    Image.new(mode, size, color).save(path)


def test_suggest_output_dir(tmp_path: Path) -> None:
    src = tmp_path / "ferias"
    src.mkdir()
    assert suggest_output_dir(src) == src.parent / "ferias_com_marca_dagua"


def test_validate_paths_blocks_same_dir_and_nested_recursive_dir(tmp_path: Path) -> None:
    wm = tmp_path / "logo.png"
    _save_image(wm, (40, 40), mode="RGBA")
    src = tmp_path / "fotos"
    src.mkdir()

    with pytest.raises(ValueError, match="igual à pasta de origem"):
        validate_paths(wm, src, src, include_subfolders=False)

    with pytest.raises(ValueError, match="dentro da pasta de origem"):
        validate_paths(wm, src, src / "saida", include_subfolders=True)


def test_process_batch_creates_output_and_preserves_originals(tmp_path: Path) -> None:
    wm = tmp_path / "logo.png"
    _save_image(wm, (40, 40), mode="RGBA")

    src = tmp_path / "fotos"
    _save_image(src / "foto1.jpg")
    _save_image(src / "foto2.png", mode="RGBA")
    _save_image(src / "sub" / "foto3.webp")
    (src / "notas.txt").write_text("ignorar", encoding="utf-8")

    out = tmp_path / "saida"
    progress_calls: list[tuple[int, int]] = []

    result = process_batch(
        watermark_path=wm,
        input_dir=src,
        output_dir=out,
        config=WatermarkConfig(include_subfolders=False),
        progress_callback=lambda done, total, _: progress_calls.append((done, total)),
    )

    assert result.total == 2
    assert result.processed == 2
    assert not result.errors
    assert not result.cancelled
    assert (out / "foto1.jpg").exists()
    assert (out / "foto2.png").exists()
    assert not (out / "sub" / "foto3.webp").exists()
    assert not (out / "notas.txt").exists()
    assert len(progress_calls) == 2


def test_process_batch_with_subfolders_and_corrupted_file(tmp_path: Path) -> None:
    wm = tmp_path / "logo.png"
    _save_image(wm, (40, 40), mode="RGBA")

    src = tmp_path / "fotos"
    _save_image(src / "ok.jpg")
    _save_image(src / "evento" / "ok2.png")
    (src / "corrompida.jpg").write_bytes(b"nao e uma imagem valida")

    out = tmp_path / "saida"
    result = process_batch(
        watermark_path=wm,
        input_dir=src,
        output_dir=out,
        config=WatermarkConfig(include_subfolders=True),
    )

    assert result.total == 3
    assert result.processed == 2
    assert len(result.errors) == 1
    assert result.errors[0].file_path.name == "corrompida.jpg"
    assert (out / "ok.jpg").exists()
    assert (out / "evento" / "ok2.png").exists()


def test_collect_images_excludes_watermark_inside_input_folder(tmp_path: Path) -> None:
    src = tmp_path / "fotos"
    wm = src / "marca.png"
    _save_image(wm, (30, 30), mode="RGBA")
    _save_image(src / "foto.jpg")

    found = collect_images(src, include_subfolders=False, excluded_files={wm})
    assert [p.name for p in found] == ["foto.jpg"]


def test_process_batch_respects_cancel_event(tmp_path: Path) -> None:
    wm = tmp_path / "logo.png"
    _save_image(wm, (20, 20), mode="RGBA")

    src = tmp_path / "fotos"
    for i in range(5):
        _save_image(src / f"foto_{i}.jpg")

    cancel_event = threading.Event()
    cancel_event.set()

    out = tmp_path / "saida"
    result = process_batch(
        watermark_path=wm,
        input_dir=src,
        output_dir=out,
        config=WatermarkConfig(),
        cancel_event=cancel_event,
        max_workers=1,
    )

    assert result.cancelled is True
