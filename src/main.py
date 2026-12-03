from pathlib import Path
import sys

# Permite executar tanto via `python -m src.main` quanto via `python src/main.py`
if __package__ in (None, ""):
    project_root = str(Path(__file__).resolve().parent.parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from src.ui.app import WatermarkApp


def main() -> None:
    app = WatermarkApp()
    app.mainloop()


if __name__ == "__main__":
    main()
