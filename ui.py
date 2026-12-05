"""Old entry point, kept so that `streamlit run ui.py` (README 1.x, Dockerfile) still works."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
