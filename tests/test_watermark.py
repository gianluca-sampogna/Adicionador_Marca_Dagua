from pathlib import Path

from PIL import Image, ImageOps
import pytest

from src.core.config import WatermarkConfig, WatermarkPosition
from src.core.watermark import (
    apply_opacity,
    apply_watermark_to_image,
    calculate_grid_positions,
    calculate_position,
    calculate_watermark_size,
    load_watermark,
    process_single_file,
)


def _create_solid_image(size: tuple[int, int], color: tuple[int, ...], mode: str = "RGB") -> Image.Image:
    return Image.new(mode, size, color)


def test_calculate_watermark_size_preserves_aspect_ratio() -> None:
    assert calculate_watermark_size((1000, 800), (200, 100), 20.0) == (200, 100)


def test_calculate_watermark_size_caps_height_on_wide_panorama() -> None:
    width, height = calculate_watermark_size((1000, 100), (100, 400), 50.0)
    assert height == 100
    assert width == 25


def test_calculate_position_corners_and_center() -> None:
    base = (1000, 500)
    wm = (100, 50)
    # min(1000, 500) * 10% = 50px de margem uniforme
    assert calculate_position(base, wm, WatermarkPosition.TOP_LEFT, 10.0) == (50, 50)
    assert calculate_position(base, wm, WatermarkPosition.BOTTOM_RIGHT, 10.0) == (850, 400)
    assert calculate_position(base, wm, WatermarkPosition.CENTER, 10.0) == (450, 225)


def test_apply_opacity_scales_alpha_channel() -> None:
    wm = _create_solid_image((10, 10), (255, 0, 0, 200), mode="RGBA")
    semi = apply_opacity(wm, 50.0)
    assert semi.getpixel((5, 5))[3] == 100


def test_apply_watermark_modifies_target_corner_and_keeps_opposite_intact() -> None:
    base = _create_solid_image((200, 200), (0, 0, 0), mode="RGB")
    wm = _create_solid_image((50, 50), (255, 255, 255, 255), mode="RGBA")
    config = WatermarkConfig(
        position=WatermarkPosition.BOTTOM_RIGHT,
        scale_percent=25.0,
        opacity_percent=100.0,
        margin_percent=0.0,
    )

    result = apply_watermark_to_image(base, wm, config)
    assert result.getpixel((0, 0))[:3] == (0, 0, 0)
    assert result.getpixel((199, 199))[:3] == (255, 255, 255)


def test_exif_orientation_is_applied_before_watermark(tmp_path: Path) -> None:
    # Imagem 200x100 com EXIF Orientation=6 (90° horário -> deve virar 100x200)
    img_path = tmp_path / "rotated.jpg"
    wm_path = tmp_path / "wm.png"
    out_path = tmp_path / "out.jpg"

    base = _create_solid_image((200, 100), (20, 40, 60), mode="RGB")
    exif = base.getexif()
    exif[274] = 6
    base.save(img_path, format="JPEG", exif=exif)

    _create_solid_image((40, 20), (255, 255, 255, 255), mode="RGBA").save(wm_path)

    wm_rgba = load_watermark(wm_path)
    process_single_file(img_path, out_path, wm_rgba, WatermarkConfig())

    with Image.open(out_path) as saved:
        assert saved.size == (100, 200)


def test_config_validation_rejects_out_of_range_values() -> None:
    with pytest.raises(ValueError):
        WatermarkConfig(scale_percent=0.0)
    with pytest.raises(ValueError):
        WatermarkConfig(opacity_percent=150.0)
    with pytest.raises(ValueError):
        WatermarkConfig(margin_percent=-1.0)
    with pytest.raises(ValueError):
        WatermarkConfig(jpeg_quality=0)


def test_calculate_grid_positions_staggers_each_row_uniquely() -> None:
    positions = calculate_grid_positions((1000, 1000), (150, 100), margin_percent=3.0)
    rows_by_y: dict[int, list[int]] = {}
    for x, y in positions:
        rows_by_y.setdefault(y, []).append(x)

    assert len(rows_by_y) >= 4
    # Cada linha deve ter disposição horizontal distinta das demais
    row_layouts = [tuple(xs) for xs in rows_by_y.values()]
    assert len(set(row_layouts)) == len(row_layouts)


def test_apply_watermark_grid_repeats_across_image_including_edge_clips() -> None:
    base = _create_solid_image((400, 400), (0, 0, 0), mode="RGB")
    wm = _create_solid_image((80, 80), (255, 255, 255, 255), mode="RGBA")
    config = WatermarkConfig(
        position=WatermarkPosition.GRID,
        scale_percent=20.0,
        opacity_percent=100.0,
        margin_percent=3.0,
    )

    result = apply_watermark_to_image(base, wm, config)
    expected_positions = calculate_grid_positions((400, 400), (80, 80), margin_percent=3.0)
    assert len(expected_positions) > 1
    for x, y in expected_positions:
        # Pega um ponto garantidamente visível dentro dos limites da imagem
        sample_x = max(0, min(399, x + 40))
        if x <= sample_x < x + 80:
            assert result.getpixel((sample_x, y + 40))[:3] == (255, 255, 255)
