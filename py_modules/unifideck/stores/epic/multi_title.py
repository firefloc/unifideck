"""multi_title.py — Multi-title Epic compilation expansion.

Certain Epic Games compilations ship multiple independent game
executables under a single legendary app_name.  The collection
launcher that ships with these titles fails under Proton because it
re-invokes the Epic Games Launcher via a ``com.epicgames.launcher://``
URI that doesn't exist outside of Windows.

The registry of known compilations lives in ``defaults/multi_title.json``
at the plugin root.  Adding support for a new compilation only requires
editing that JSON file — no Python changes needed.

Finding the legendary app_name for a compilation:
  ``legendary list | grep -i "<game title>"``
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from unifideck.core.types.domain import Game

logger = logging.getLogger(__name__)

_SEP = "::"


@dataclass(frozen=True)
class SubGameDescriptor:
    """One playable title inside a multi-title compilation."""

    key: str      # short unique identifier within the parent (e.g. "kh1fm")
    title: str    # human-readable title shown in the library
    exe_rel: str  # executable path relative to the compilation install root


def _load_registry() -> dict[str, list[SubGameDescriptor]]:
    """Load the multi-title registry from ``defaults/multi_title.json``.

    Returns an empty dict on any failure so a broken JSON never
    prevents the rest of the library from loading.
    """
    try:
        from unifideck.core.paths import resolve_plugin_dir
        json_path = resolve_plugin_dir(start=Path(__file__)) / "defaults" / "multi_title.json"
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("[multi_title] failed to load multi_title.json", exc_info=True)
        return {}

    registry: dict[str, list[SubGameDescriptor]] = {}
    compilations = data.get("compilations") or {}
    for app_name, entry in compilations.items():
        if not isinstance(entry, dict):
            continue
        sub_games_raw = entry.get("sub_games") or []
        descriptors: list[SubGameDescriptor] = []
        for item in sub_games_raw:
            if not isinstance(item, dict):
                continue
            key = item.get("key", "")
            title = item.get("title", "")
            exe_rel = item.get("exe_rel", "")
            if key and title and exe_rel:
                descriptors.append(SubGameDescriptor(key=key, title=title, exe_rel=exe_rel))
        if descriptors:
            registry[app_name] = descriptors

    logger.debug(
        "[multi_title] loaded %d compilation(s) from multi_title.json",
        len(registry),
    )
    return registry


#: Loaded once at import time from defaults/multi_title.json.
REGISTRY: dict[str, list[SubGameDescriptor]] = _load_registry()


def make_sub_game_id(parent_app_name: str, key: str) -> str:
    """Build a synthetic store_game_id for a sub-game entry."""
    return f"{parent_app_name}{_SEP}{key}"


def parse_sub_game_id(store_game_id: str) -> tuple[str, str] | None:
    """Return ``(parent_app_name, key)`` if this is a sub-game ID, else None."""
    if _SEP in store_game_id:
        parent, _, key = store_game_id.partition(_SEP)
        return parent, key
    return None


def expand_compilation(parent: Game) -> list[Game]:
    """Return one ``Game`` per sub-title in a known compilation.

    Returns an empty list when ``parent`` is not a registered
    multi-title compilation.  A sub-game is marked ``installed``
    only when the parent is installed **and** its specific executable
    exists on disk.
    """
    descriptors = REGISTRY.get(parent.store_game_id)
    if not descriptors:
        return []

    sub_games: list[Game] = []
    for desc in descriptors:
        exe_path: str | None = None
        if parent.installed and parent.install_path:
            candidate = Path(parent.install_path) / desc.exe_rel
            if candidate.is_file():
                exe_path = str(candidate)

        sub_games.append(
            Game(
                app_id=parent.app_id,
                store=parent.store,
                store_game_id=make_sub_game_id(parent.store_game_id, desc.key),
                title=desc.title,
                installed=parent.installed and exe_path is not None,
                install_path=parent.install_path,
                exe_path=exe_path,
                size_bytes=0,
                tags=list(parent.tags),
                icon_url=parent.icon_url,
                hero_url=parent.hero_url,
                logo_url=parent.logo_url,
                metadata={
                    **parent.metadata,
                    "parent_app_name": parent.store_game_id,
                    "sub_game_key": desc.key,
                    "is_sub_game": True,
                },
            )
        )
    return sub_games
