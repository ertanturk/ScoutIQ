"""Module for managing the player watchlist dataset."""

import json
import logging
from pathlib import Path
from typing import Any

from rich.logging import RichHandler

from .data_handler import DataHandler  # noqa: TC001

logger = logging.getLogger(__name__)


class WatchlistManager:
    """Handles persistence and retrieval of watchlisted player profiles."""

    def __init__(self, watchlist_path: str, data_handler: DataHandler) -> None:
        self.watchlist_path = Path(watchlist_path)
        self.data_handler = data_handler
        self._watchlist: set[int] = set()
        self.load_watchlist()

    def load_watchlist(self) -> None:
        """Load watchlist player IDs from disk safely."""
        if not self.watchlist_path.exists():
            self._watchlist = set()
            return

        try:
            with self.watchlist_path.open(encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, list):
                self._watchlist = {int(x) for x in data if str(x).isdigit()}
            logger.info("Loaded %d players into watchlist.", len(self._watchlist))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("Failed to load watchlist from %s: %s", self.watchlist_path, exc)
            self._watchlist = set()

    def save_watchlist(self) -> None:
        """Persist current watchlist IDs back to disk."""
        try:
            with self.watchlist_path.open(mode="w", encoding="utf-8") as file:
                json.dump(sorted(self._watchlist), file, indent=2)
        except OSError as exc:
            logger.exception("Failed to save watchlist")
            raise RuntimeError("Could not save watchlist data.") from exc

    def is_in_watchlist(self, player_id: int) -> bool:
        """Check if a player ID exists in the watchlist."""
        return int(player_id) in self._watchlist

    def toggle_watchlist(self, player_id: int) -> bool:
        """Toggle player in/out of watchlist. Returns True if now watching."""
        pid = int(player_id)
        if pid in self._watchlist:
            self._watchlist.discard(pid)
            self.save_watchlist()
            return False

        self._watchlist.add(pid)
        self.save_watchlist()
        return True

    def clear_all(self) -> None:
        """Wipe the watchlist data entirely."""
        self._watchlist.clear()
        self.save_watchlist()

    def get_watchlist_players(self) -> list[dict[str, Any]]:
        """Resolve all watchlisted IDs into complete player profile objects."""
        if not self.data_handler.players:
            self.data_handler.load_dataset()

        return [player for player in self.data_handler.players if self.is_in_watchlist(int(player.get("ID", -1)))]


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
