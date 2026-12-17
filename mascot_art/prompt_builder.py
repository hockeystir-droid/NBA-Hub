"""Builds the image prompt for one team from nba_mascots.json + style.json. Pure functions, no network."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def load_style(path: Path | None = None) -> dict:
    return json.loads((path or HERE / "style.json").read_text())

def load_teams(path: Path | None = None) -> dict[str, dict]:
    data = json.loads((path or HERE / "nba_mascots.json").read_text())
    return {t["abbr"]: t for t in data["teams"]}

def _color(c: dict) -> str:
    return f'{c["name"]} ({c["hex"]})'

def build_prompt(team: dict, style: dict, transparent: bool = False) -> str:
    """Fill the shared template with one team's character, palette, pose and backdrop."""
    bg = style["background_transparent"] if transparent else style["background_scene"].format(background=team["background"])
    return style["template"].format(
        style_block=style["style_block"],
        character=team["character"], look=team["look"], uniform=team["uniform"], props=team["props"], pose=team["pose"],
        primary=_color(team["colors"]["primary"]), secondary=_color(team["colors"]["secondary"]), accent=_color(team["colors"]["accent"]),
        background_text=bg,
    )
