"""multi_title.py — Multi-title Epic compilation expansion.

Certain Epic Games compilations ship multiple independent game
executables under a single legendary app_name.  The collection
launcher that ships with these titles fails under Proton because it
re-invokes the Epic Games Launcher via a ``com.epicgames.launcher://``
URI that doesn't exist outside of Windows.

This module maintains a static registry of known compilations and
their individual executable paths.  ``expand_compilation`` turns one
``Game`` entry for the parent into additional ``Game`` entries — one
per playable title — so the user can launch any sub-title directly
from the UnifyDeck library without going through the broken launcher.

Finding the legendary app_name for a compilation:
  ``legendary list | grep -i "<game title>"``
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from unifideck.core.types.domain import Game

_SEP = "::"


@dataclass(frozen=True)
class SubGameDescriptor:
    """One playable title inside a multi-title compilation."""

    key: str      # short unique identifier within the parent (e.g. "kh1fm")
    title: str    # human-readable title shown in the library
    exe_rel: str  # executable path relative to the compilation install root


#: Registry of known multi-title compilations.
#: Keys are the legendary ``app_name`` values.
#: Verify with: ``legendary list | grep -i "<title>"``
REGISTRY: dict[str, list[SubGameDescriptor]] = {
    # KINGDOM HEARTS HD 1.5+2.5 ReMIX
    "KingdomHearts": [
        SubGameDescriptor(
            "kh1fm",
            "KINGDOM HEARTS Final Mix",
            "KINGDOM HEARTS Final Mix.exe",
        ),
        SubGameDescriptor(
            "recom",
            "KINGDOM HEARTS Re:Chain of Memories",
            "KINGDOM HEARTS Re_Chain of Memories.exe",
        ),
        SubGameDescriptor(
            "kh2fm",
            "KINGDOM HEARTS II Final Mix",
            "KINGDOM HEARTS II Final Mix.exe",
        ),
        SubGameDescriptor(
            "bbsfm",
            "KINGDOM HEARTS Birth by Sleep Final Mix",
            "KINGDOM HEARTS Birth by Sleep Final Mix.exe",
        ),
        SubGameDescriptor(
            "days",
            "KINGDOM HEARTS 358/2 Days",
            "KINGDOM HEARTS 358-2 Days.exe",
        ),
        SubGameDescriptor(
            "recoded",
            "KINGDOM HEARTS Re:coded",
            "KINGDOM HEARTS Re_coded.exe",
        ),
    ],
    # KINGDOM HEARTS HD 2.8 Final Chapter Prologue
    "KingdomHearts2_8": [
        SubGameDescriptor(
            "ddd",
            "KINGDOM HEARTS Dream Drop Distance HD",
            "KINGDOM HEARTS Dream Drop Distance HD.exe",
        ),
        SubGameDescriptor(
            "02bbs",
            "KINGDOM HEARTS 0.2 Birth by Sleep -A fragmentary passage-",
            "KINGDOM HEARTS 0.2 Birth by Sleep -A fragmentary passage-.exe",
        ),
        SubGameDescriptor(
            "xbc",
            "KINGDOM HEARTS χ Back Cover (Movie)",
            "KINGDOM HEARTS χ Back Cover (Movie).exe",
        ),
    ],
}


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
