from .config import SUPPORTED_IMAGE_EXTENSIONS, WatermarkConfig, WatermarkPosition
from .processor import BatchResult, FileError, collect_images, process_batch, suggest_output_dir, validate_paths
from .watermark import apply_watermark_to_image, load_watermark, process_single_file

__all__ = [
    "BatchResult",
    "FileError",
    "SUPPORTED_IMAGE_EXTENSIONS",
    "WatermarkConfig",
    "WatermarkPosition",
    "apply_watermark_to_image",
    "collect_images",
    "load_watermark",
    "process_batch",
    "process_single_file",
    "suggest_output_dir",
    "validate_paths",
]
