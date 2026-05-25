"""Data handler for managing and processing player dataset."""

import csv
import logging
from pathlib import Path
from typing import Any, Final, Self

from rich.logging import RichHandler

from .exceptions import (
    DatasetFormatError,
    DatasetNotFoundError,
    DatasetReadError,
    DatasetWriteError,
    InvalidAttributeValueError,
    InvalidFilterCriteriaError,
    InvalidPositionError,
    InvalidUpdateFieldError,
    NoPlayerDataError,
    PlayerNotFoundError,
)

logger = logging.getLogger(__name__)
AVAILABLE_FIELDS: Final = frozenset(
    {
        "NAME",
        "SURNAME",
        "AGE",
        "POSITION",
        "MARKET VALUE",
        "FINISHING",
        "DRIBBLING",
        "FIRST TOUCH",
        "HEADING",
        "CORNERS",
        "MARKING",
        "CROSSING",
        "PASSING",
        "PENALTY TAKING",
        "FREE KICK TAKING",
        "TECHNIQUE",
        "TACKLING",
        "LONG SHOTS",
        "LONG THROWS",
        "AGGRESSION",
        "BRAVERY",
        "WORK RATE",
        "DECISIONS",
        "DETERMINATION",
        "CONCENTRATION",
        "LEADERSHIP",
        "ANTICIPATION",
        "FLAIR",
        "POSITIONING",
        "COMPOSURE",
        "TEAMWORK",
        "OFF THE BALL",
        "VISION",
        "AGILITY",
        "STAMINA",
        "BALANCE",
        "STRENGTH",
        "PACE",
        "ACCELERATION",
        "NATURAL FITNESS",
        "JUMPING REACH",
        "GOALKEEPING ABILITY",
    }
)

VALID_POSITIONS: Final = frozenset(
    {
        "GK",
        "RB",
        "CB",
        "LB",
        "RWB",
        "LWB",
        "CDM",
        "CM",
        "CAM",
        "RM",
        "LM",
        "RW",
        "LW",
        "CF",
        "ST",
    }
)

MAX_VALUE: Final = 20
CACHE_SIZE: Final = 256
MIN_VALUE: Final = 1
EXACT_MATCH_FIELDS: Final = frozenset({"NAME", "SURNAME", "POSITION"})
UNBOUNDED_NUMERIC_FIELDS: Final = frozenset({"AGE", "MARKET VALUE"})


class DataHandler:
    """Class for handling player dataset operations."""

    _instance = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:  # noqa: ARG004, ANN401
        """Singleton pattern to ensure only one instance of DataHandle exists."""
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        dataset_path: str,
    ) -> None:
        if not getattr(self, "initialized", False):
            self.dataset_path = dataset_path
            self.players = []
            self.playerIndex = {}
            self.playerNameIndex = {}
            self._search_cache = {}
            self.initialized = True

    def load_dataset(self) -> None:
        """Load the player dataset from the specified path."""
        dataset_path = Path(self.dataset_path)
        if dataset_path.exists():
            if not self.players and not self.playerIndex:
                try:
                    with dataset_path.open(encoding="utf-8") as file:
                        reader = csv.DictReader(file)
                        new_players = []
                        id_index = {}
                        name_index = {}
                        for row in reader:
                            player_id = int(row["ID"])
                            row["ID"] = player_id
                            row["NAME"] = row["NAME"].strip()
                            row["SURNAME"] = row["SURNAME"].strip()
                            player_name_key = f"{row['NAME']} {row['SURNAME']}"
                            for key in row:
                                if key not in EXACT_MATCH_FIELDS and key not in {  # noqa: SIM102
                                    "ID",
                                    "PLAYER IMAGE",
                                }:
                                    if row[key]:
                                        row[key] = int(row[key])
                            new_players.append(row)
                            id_index[player_id] = row
                            name_index[player_name_key] = row
                        self.players.extend(new_players)
                        self.playerIndex.update(id_index)
                        self.playerNameIndex.update(name_index)
                    logger.info("Loaded %s players from dataset.", len(self.players))
                except (ValueError, KeyError) as exc:
                    logger.exception("Data format error while loading dataset.")
                    raise DatasetFormatError("Data format error while loading dataset.") from exc
                except OSError as exc:
                    logger.exception("File error while loading dataset.")
                    raise DatasetReadError("File error while loading dataset.") from exc
            else:
                logger.warning("Dataset already loaded. Skipping reload.")
        else:
            logger.error("Dataset file not found at path: %s", self.dataset_path)
            raise DatasetNotFoundError(f"Dataset file not found at path: {self.dataset_path}")

    def filter_players(self, criteria: dict) -> list:
        """Filter players based on given criteria."""
        if not criteria:
            logger.info("No criteria provided for filtering. Returning all players.")
            return self.players
        if not set(criteria).issubset(AVAILABLE_FIELDS):
            logger.warning("Criteria fields are not recognized. Ignoring unrecognized fields.")
            raise InvalidFilterCriteriaError("Criteria fields are not recognized.")
        if "POSITION" in criteria and criteria["POSITION"] not in VALID_POSITIONS:
            logger.warning("Invalid position provided: %s. Returning all players.", criteria["POSITION"])
            raise InvalidPositionError(f"Invalid position provided: {criteria['POSITION']}")

        # Validate that stat attributes are between 1 and 20
        for key, value in criteria.items():
            if key not in EXACT_MATCH_FIELDS and key not in UNBOUNDED_NUMERIC_FIELDS:  # noqa: SIM102
                if not isinstance(value, int) or not (MIN_VALUE <= value <= MAX_VALUE):
                    logger.warning(
                        "Invalid value for %s: %s. Must be a number between 1 and 20. Returning all players.",
                        key,
                        value,
                    )
                    raise InvalidAttributeValueError(
                        f"Invalid value for {key}: {value}. Must be a number between 1 and 20."
                    )
        filtered_players = [
            player
            for player in self.players
            if all(
                str(player.get(key, "")).lower() == str(value).lower()
                if key in EXACT_MATCH_FIELDS
                else player.get(key) is not None and player.get(key) >= value
                for key, value in criteria.items()
            )
        ]
        logger.info("Filtered players count: %s based on criteria: %s", len(filtered_players), criteria)
        return filtered_players

    def search_players_by_name(self, query: str) -> list[dict]:
        """Search for players by partial match on name or surname."""
        if not query:
            return []
        query_lower = query.lower()
        if query_lower in self._search_cache:
            return self._search_cache[query_lower]
        results = [
            player
            for player in self.players
            if query_lower in str(player.get("NAME", "")).lower()
            or query_lower in str(player.get("SURNAME", "")).lower()
        ]
        if len(self._search_cache) >= CACHE_SIZE:
            self._search_cache.pop(next(iter(self._search_cache)))
        self._search_cache[query_lower] = results
        return results

    def search_players_by_name_to_correct_position(self, query: str, position: str) -> list[dict]:
        """Search for players by partial match on name or surname. and return only those who play in the specified position."""  # noqa: E501
        players = self.search_players_by_name(query)
        valid_players = []
        if position and position in VALID_POSITIONS:
            valid_players = [player for player in players if player.get("POSITION") == position]
        return valid_players

    def paginate_players(self, players: list, page: int, page_size: int) -> list:
        """Paginate the list of players."""
        if page < 1 or page_size < 1:
            logger.warning(
                "Invalid pagination parameters: page=%s, page_size=%s. Returning all players.", page, page_size
            )
            return players
        start = (page - 1) * page_size
        end = start + page_size
        paginated_players = players[start:end]
        logger.info(
            "Paginated players count: %s for page: %s with page size: %s", len(paginated_players), page, page_size
        )
        return paginated_players

    def sort_filter_players(self, players: list, sort_by: str, reverse: bool = False) -> list:  # noqa: FBT001, FBT002
        """Sort players based on the criteria."""
        if sort_by and sort_by in AVAILABLE_FIELDS:
            players.sort(key=lambda x: x.get(sort_by, 0), reverse=reverse)
        return players

    def get_player_info(self, player_id: int) -> dict:
        """Get detailed information about a specific player."""
        return self.playerIndex.get(player_id, {})

    def update_player_info(self, player_id: int, updates: dict) -> tuple[dict, int]:
        """Update information for a specific player."""
        if player_id not in self.playerIndex:
            logger.error("Player ID %s not found. Cannot update.", player_id)
            raise PlayerNotFoundError(f"Player ID {player_id} not found. Cannot update.")
        if not set(updates).issubset(AVAILABLE_FIELDS):
            logger.warning("Update fields are not recognized. Ignoring unrecognized fields.")
            raise InvalidUpdateFieldError("Update fields are not recognized.")
        if "POSITION" in updates and updates["POSITION"] not in VALID_POSITIONS:
            logger.warning("Invalid position provided in updates: %s. Update aborted.", updates["POSITION"])
            raise InvalidPositionError(f"Invalid position provided in updates: {updates['POSITION']}")
        for key, value in updates.items():
            if key not in EXACT_MATCH_FIELDS and key not in UNBOUNDED_NUMERIC_FIELDS:  # noqa: SIM102
                if not isinstance(value, int) or not (MIN_VALUE <= value <= MAX_VALUE):
                    logger.warning(
                        "Invalid value for %s in updates: %s. Must be a number between 1 and 20. Update aborted.",
                        key,
                        value,
                    )
                    raise InvalidAttributeValueError(
                        f"Invalid value for {key} in updates: {value}. Must be a number between 1 and 20."
                    )
        player = self.playerIndex[player_id]
        player.update(updates)
        self._search_cache.clear()
        return updates, player_id

    def save_dataset(self, updates: dict) -> None:
        """Save the current player dataset back to the file after applying all updates."""
        for player_id, changes in updates.items():
            if player_id in self.playerIndex:
                self.playerIndex[player_id].update(changes)
            else:
                logger.warning("Player ID %s in updates not found in dataset. Skipping.", player_id)

        if not self.players:
            logger.warning("No player data available to save.")
            raise NoPlayerDataError("No player data available to save.")

        dataset_path = Path(self.dataset_path)
        fieldnames = list(self.players[0].keys())

        try:
            with dataset_path.open(mode="w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(self.players)
            logger.info("Successfully saved %s players to dataset.", len(self.players))
        except OSError as exc:
            logger.exception("File error while saving dataset.")
            raise DatasetWriteError("File error while saving dataset.") from exc

    def __str__(self) -> str:
        """Return a string representation of the DataHandler."""
        return f"DataHandler(dataset_path={self.dataset_path}, players_count={len(self.players)}, is_loaded={bool(self.players)}, initialized={self._instance is not None})"  # noqa: E501


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
