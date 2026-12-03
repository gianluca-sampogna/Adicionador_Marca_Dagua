from pathlib import Path

from PIL import Image, ImageOps

from .config import WatermarkConfig, WatermarkPosition


def load_watermark(watermark_path: Path) -> Image.Image:
    """Carrega a imagem de marca d'água em RGBA pronta para reutilização no lote."""
    with Image.open(watermark_path) as img:
        transposed = ImageOps.exif_transpose(img)
        rgba = transposed.convert("RGBA")
        rgba.load()
        return rgba


def calculate_watermark_size(
    base_size: tuple[int, int],
    watermark_size: tuple[int, int],
    scale_percent: float,
) -> tuple[int, int]:
    """Calcula dimensões proporcionais da marca d'água sem exceder a altura da foto."""
    base_w, base_h = base_size
    wm_w, wm_h = watermark_size

    target_w = max(1, int(round(base_w * (scale_percent / 100.0))))
    target_h = max(1, int(round(target_w * (wm_h / wm_w))))

    if target_h > base_h:
        target_h = base_h
        target_w = max(1, int(round(target_h * (wm_w / wm_h))))

    return target_w, target_h


def apply_opacity(watermark_rgba: Image.Image, opacity_percent: float) -> Image.Image:
    """Ajusta o canal alfa da marca d'água proporcionalmente à opacidade configurada."""
    if opacity_percent >= 100.0:
        return watermark_rgba

    factor = opacity_percent / 100.0
    result = watermark_rgba.copy()
    alpha = result.getchannel("A")
    adjusted_alpha = alpha.point(lambda value: int(round(value * factor)))
    result.putalpha(adjusted_alpha)
    return result


def calculate_position(
    base_size: tuple[int, int],
    watermark_size: tuple[int, int],
    position: WatermarkPosition,
    margin_percent: float,
) -> tuple[int, int]:
    """Calcula coordenadas (x, y) usando margem uniforme baseada na menor dimensão da foto."""
    base_w, base_h = base_size
    wm_w, wm_h = watermark_size
    margin = int(round(min(base_w, base_h) * (margin_percent / 100.0)))

    if position in (
        WatermarkPosition.TOP_LEFT,
        WatermarkPosition.MIDDLE_LEFT,
        WatermarkPosition.BOTTOM_LEFT,
    ):
        x = margin
    elif position in (
        WatermarkPosition.TOP_CENTER,
        WatermarkPosition.CENTER,
        WatermarkPosition.BOTTOM_CENTER,
    ):
        x = (base_w - wm_w) // 2
    else:
        x = base_w - wm_w - margin

    if position in (
        WatermarkPosition.TOP_LEFT,
        WatermarkPosition.TOP_CENTER,
        WatermarkPosition.TOP_RIGHT,
    ):
        y = margin
    elif position in (
        WatermarkPosition.MIDDLE_LEFT,
        WatermarkPosition.CENTER,
        WatermarkPosition.MIDDLE_RIGHT,
    ):
        y = (base_h - wm_h) // 2
    else:
        y = base_h - wm_h - margin

    x = max(0, min(x, max(0, base_w - wm_w)))
    y = max(0, min(y, max(0, base_h - wm_h)))
    return x, y


_GOLDEN_RATIO_STEP = 0.3819660112501051


def calculate_grid_positions(
    base_size: tuple[int, int],
    watermark_size: tuple[int, int],
    margin_percent: float,
) -> list[tuple[int, int]]:
    """Calcula coordenadas (x, y) em estilo papel de parede com deslocamento progressivo por linha.

    Cada linha recebe um deslocamento horizontal irracional (conjugado da razão áurea)
    sobre o passo horizontal, garantindo que linhas diferentes não repitam o mesmo alinhamento.
    """
    base_w, base_h = base_size
    wm_w, wm_h = watermark_size

    margin = int(round(min(base_w, base_h) * (margin_percent / 100.0)))
    gap_x = (wm_w // 2) + margin
    gap_y = (wm_h // 2) + margin

    step_x = max(1, wm_w + gap_x)
    step_y = max(1, wm_h + gap_y)

    usable_h = max(wm_h, base_h - 2 * margin)
    rows = max(1, (usable_h + gap_y) // step_y)
    grid_h = rows * wm_h + (rows - 1) * gap_y
    start_y = max(0, (base_h - grid_h) // 2)

    positions: list[tuple[int, int]] = []
    for row in range(rows):
        y = start_y + row * step_y
        row_offset = int(round(((row * _GOLDEN_RATIO_STEP) % 1.0) * step_x))
        x = ((margin + row_offset) % step_x) - step_x
        while x < base_w:
            if x + wm_w > 0:
                positions.append((x, y))
            x += step_x

    return positions


def apply_watermark_to_image(
    base_image: Image.Image,
    watermark_rgba: Image.Image,
    config: WatermarkConfig,
) -> Image.Image:
    """Aplica a marca d'água sobre uma imagem PIL, corrigindo orientação EXIF."""
    oriented = ImageOps.exif_transpose(base_image)
    base_rgba = oriented.convert("RGBA")

    target_size = calculate_watermark_size(
        base_rgba.size, watermark_rgba.size, config.scale_percent
    )
    resized_wm = watermark_rgba.resize(target_size, Image.Resampling.LANCZOS)
    final_wm = apply_opacity(resized_wm, config.opacity_percent)

    overlay = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    if config.position == WatermarkPosition.GRID:
        for pos_x, pos_y in calculate_grid_positions(
            base_rgba.size, final_wm.size, config.margin_percent
        ):
            overlay.paste(final_wm, (pos_x, pos_y), final_wm)
    else:
        pos_x, pos_y = calculate_position(
            base_rgba.size, final_wm.size, config.position, config.margin_percent
        )
        overlay.paste(final_wm, (pos_x, pos_y), final_wm)

    return Image.alpha_composite(base_rgba, overlay)


def process_single_file(
    input_path: Path,
    output_path: Path,
    watermark_rgba: Image.Image,
    config: WatermarkConfig,
) -> None:
    """Lê uma imagem, aplica a marca d'água e salva no destino preservando o formato."""
    with Image.open(input_path) as source:
        icc_profile = source.info.get("icc_profile")
        composed = apply_watermark_to_image(source, watermark_rgba, config)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    ext = output_path.suffix.lower()

    save_kwargs: dict[str, object] = {}
    if icc_profile:
        save_kwargs["icc_profile"] = icc_profile

    if ext in (".jpg", ".jpeg"):
        image_to_save = composed.convert("RGB")
        save_kwargs["quality"] = config.jpeg_quality
        save_kwargs["optimize"] = True
        image_to_save.save(output_path, format="JPEG", **save_kwargs)
    elif ext == ".webp":
        save_kwargs["quality"] = config.jpeg_quality
        composed.save(output_path, format="WEBP", **save_kwargs)
    elif ext == ".bmp":
        composed.convert("RGB").save(output_path, format="BMP")
    else:
        composed.save(output_path, format="PNG", **save_kwargs)
