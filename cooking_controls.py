from pathlib import Path

import streamlit.components.v1 as components


APP_DIR = Path(__file__).resolve().parent
CONTROLS_COMPONENT = components.declare_component(
    "savemeal_cooking_controls",
    path=str(APP_DIR / "components" / "cooking_controls"),
)
