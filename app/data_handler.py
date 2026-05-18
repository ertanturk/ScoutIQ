"""Data handler for managing and processing player dataset."""

import csv
import logging
from pathlib import Path
from typing import Any, Final, Self

from rich.logging import RichHandler

logger = logging.getLogger(__name__)
available_fields: Final = frozenset(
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

valid_positions: Final = frozenset(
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
MIN_VALUE: Final = 1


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
        self.dataset_path = dataset_path
        self.players = []
        self.playerIndex = {}

    def load_dataset(self) -> None:
        """Load the player dataset from the specified path."""
        dataset_path = Path(self.dataset_path)
        if dataset_path.exists():
            if not self.players and not self.playerIndex:
                try:
                    with dataset_path.open(encoding="utf-8") as file:
                        reader = csv.DictReader(file)
                        new_players = []
                        new_index = {}
                        for row in reader:
                            player_id = int(row["ID"])
                            new_players.append(row)
                            new_index[player_id] = row
                        self.players.extend(new_players)
                        self.playerIndex.update(new_index)
                    logger.info("Loaded %s players from dataset.", len(self.players))
                except ValueError, KeyError:
                    logger.exception("Data format error while loading dataset.")
                except OSError:
                    logger.exception("File error while loading dataset.")
            else:
                logger.warning("Dataset already loaded. Skipping reload.")
        else:
            logger.error("Dataset file not found at path: %s", self.dataset_path)

    def filter_players(self, criteria: dict) -> list:
        """Filter players based on given criteria."""
        if not criteria:
            logger.info("No criteria provided for filtering. Returning all players.")
            return self.players
        if not set(criteria).issubset(available_fields):
            logger.warning("Criteria fields are not recognized. Ignoring unrecognized fields.")
            return self.players
        if "POSITION" in criteria and criteria["POSITION"] not in valid_positions:
            logger.warning(
                "Invalid position provided: %s. Returning all players.", criteria["POSITION"]
            )
            return self.players
        exact_match_fields = {"NAME", "SURNAME", "POSITION"}
        unbounded_numeric_fields = {"AGE", "MARKET VALUE"}

        # Validate that stat attributes are between 1 and 20
        for key, value in criteria.items():
            if key not in exact_match_fields and key not in unbounded_numeric_fields:  # noqa: SIM102
                if not isinstance(value, (int, float)) or not (MIN_VALUE <= value <= MAX_VALUE):
                    logger.warning(
                        "Invalid value for %s: %s. Must be a number between 1 and 20. Returning all players.",  # noqa: E501
                        key,
                        value,
                    )
                    return self.players
        filtered_players = [
            player
            for player in self.players
            if all(
                player.get(key) == value
                if key in exact_match_fields
                else player.get(key) is not None and player.get(key) >= value
                for key, value in criteria.items()
            )
        ]
        logger.info(
            "Filtered players count: %s based on criteria: %s", len(filtered_players), criteria
        )
        return filtered_players

    def get_player_info(self, player_id: int) -> dict:
        """Get detailed information about a specific player."""

    def update_player_info(self, player_id: int, updates: dict) -> None:
        """Update information for a specific player."""

    def save_dataset(self) -> None:
        """Save the current player dataset back to the file."""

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
