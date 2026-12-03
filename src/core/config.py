from dataclasses import dataclass
from enum import Enum

SUPPORTED_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
)


class WatermarkPosition(str, Enum):
    TOP_LEFT = "Superior Esquerdo"
    TOP_CENTER = "Superior Centro"
    TOP_RIGHT = "Superior Direito"
    MIDDLE_LEFT = "Meio Esquerdo"
    CENTER = "Centro"
    MIDDLE_RIGHT = "Meio Direito"
    BOTTOM_LEFT = "Inferior Esquerdo"
    BOTTOM_CENTER = "Inferior Centro"
    BOTTOM_RIGHT = "Inferior Direito"
    GRID = "Em grade"


@dataclass(frozen=True)
class WatermarkConfig:
    position: WatermarkPosition = WatermarkPosition.BOTTOM_RIGHT
    scale_percent: float = 20.0
    opacity_percent: float = 80.0
    margin_percent: float = 3.0
    jpeg_quality: int = 95
    include_subfolders: bool = False

    def __post_init__(self) -> None:
        if not (1.0 <= self.scale_percent <= 100.0):
            raise ValueError("O tamanho da marca d'água deve estar entre 1% e 100%.")
        if not (1.0 <= self.opacity_percent <= 100.0):
            raise ValueError("A opacidade deve estar entre 1% e 100%.")
        if not (0.0 <= self.margin_percent <= 30.0):
            raise ValueError("A margem deve estar entre 0% e 30%.")
        if not (1 <= self.jpeg_quality <= 100):
            raise ValueError("A qualidade JPEG deve estar entre 1 e 100.")
