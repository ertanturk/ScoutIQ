"""SquadLoader class, which is responsible for loading and processing squad data."""

import json
import logging
from pathlib import Path
from typing import Final

from rich.logging import RichHandler

from .data_handler import VALID_POSITIONS, DataHandler
from .exceptions import (
    SquadFileNotFoundError,
    SquadFileParseError,
    SquadFileReadError,
    SquadFileTypeError,
    SquadFileValidationError,
    SquadPathNotFileError,
    SquadPresetNotFoundError,
)
from .squad_selecting import DEPTH_LINES, MAX_CENTRAL_PER_POSITION, MAX_WIDE_PER_POSITION, TACTIC_TEMPLATES

logger = logging.getLogger(__name__)

ALLOWED_KEYS: Final = frozenset({"tactic", "players"})
MAX_POSITIONS: Final = 11


class SquadLoader:
    """Class to load and manage squad data from a JSON file."""

    def __init__(self, squad_path: str) -> None:
        self.squad_path = squad_path
        self.squad_file = Path(squad_path)

    def check_squad_file_exist(self) -> bool:
        """Check if the squad file exists."""
        if not self.squad_file.exists():
            logger.error("Squad file does not exist: %s", self.squad_path)
            raise SquadFileNotFoundError(f"Squad file does not exist: {self.squad_path}")
        if not self.squad_file.is_file():
            logger.error("Squad path is not a file: %s", self.squad_path)
            raise SquadPathNotFileError(f"Squad path is not a file: {self.squad_path}")
        return True

    def validate_and_parse_squad_file(self) -> dict:  # noqa: C901, PLR0912
        """Check if the squad file has a valid JSON format and resolve presets."""
        self.check_squad_file_exist()
        if self.squad_file.suffix != ".json":
            logger.error("Squad file is not a JSON file: %s", self.squad_path)
            raise SquadFileTypeError(f"Squad file is not a JSON file: {self.squad_path}")
        try:
            with self.squad_file.open(encoding="utf-8") as file:
                squad_data = json.load(file)
        except json.JSONDecodeError as exc:
            logger.exception("Squad file is not a valid JSON")
            raise SquadFileParseError("Squad file is not a valid JSON") from exc
        except OSError as exc:
            logger.exception("Error reading squad file.")
            raise SquadFileReadError("Error reading squad file.") from exc

        if not isinstance(squad_data, dict):
            logger.error("Validation failed: Root JSON structure must be an object {}.")
            raise SquadFileValidationError("Validation failed: Root JSON structure must be an object {}.")
        if set(squad_data.keys()) != ALLOWED_KEYS:
            logger.error(
                "Validation failed: JSON must contain exactly %s. Found: %s",
                ALLOWED_KEYS,
                set(squad_data.keys()),
            )
            raise SquadFileValidationError(
                f"Validation failed: JSON must contain exactly {ALLOWED_KEYS}. Found: {set(squad_data.keys())}"
            )
        if isinstance(squad_data.get("tactic"), str):
            preset = squad_data["tactic"]
            if preset in TACTIC_TEMPLATES:
                squad_data["tactic"] = TACTIC_TEMPLATES[preset]
                logger.info("Translated preset '%s' to positional list.", preset)
            else:
                logger.error(
                    "Validation failed: '%s' is not a valid tactic preset. Available presets: %s",
                    preset,
                    list(TACTIC_TEMPLATES.keys()),
                )
                raise SquadPresetNotFoundError(f"Validation failed: '{preset}' is not a valid tactic preset.")
        if not isinstance(squad_data.get("tactic"), list) or not all(
            isinstance(pos, str) for pos in squad_data["tactic"]
        ):
            logger.error("Validation failed: 'tactic' must be a list of positions or a valid preset string.")
            raise SquadFileValidationError(
                "Validation failed: 'tactic' must be a list of positions or a valid preset string."
            )
        if not set(squad_data["tactic"]).issubset(VALID_POSITIONS):
            invalid_slots = set(squad_data["tactic"]) - VALID_POSITIONS
            logger.error(
                "Validation failed: 'tactic' contains invalid position labels: %s. Valid positions are: %s",
                invalid_slots,
                VALID_POSITIONS,
            )
            raise SquadFileValidationError(
                f"Validation failed: 'tactic' contains invalid position labels: {invalid_slots}."
            )
        if len(squad_data["tactic"]) > MAX_POSITIONS:
            logger.error(
                "Validation failed: 'tactic' cannot contain more than %d positions. Found: %d",
                MAX_POSITIONS,
                len(squad_data["tactic"]),
            )
            raise SquadFileValidationError(
                f"Validation failed: 'tactic' cannot contain more than {MAX_POSITIONS} positions."
            )
        if squad_data["tactic"].count("GK") != 1:
            logger.error("Validation failed: 'tactic' configuration must include exactly one 'GK'.")
            raise SquadFileValidationError("Validation failed: 'tactic' configuration must include exactly one 'GK'.")
        self.wide_positions_limit_check(squad_data["tactic"])
        self.central_position_limit_check(squad_data["tactic"])
        self.horizontal_position_limit_check(squad_data["tactic"])
        if not isinstance(squad_data.get("players"), list) or not all(
            isinstance(name, str) for name in squad_data["players"]
        ):
            logger.error("Validation failed: 'players' must be a list containing text player names only.")
            raise SquadFileValidationError(
                "Validation failed: 'players' must be a list containing text player names only."
            )

        logger.info("File passed layout verification successfully.")
        return squad_data

    def wide_positions_limit_check(self, positions: list[str]) -> bool:
        """Check that no specific wide position exceeds the maximum limit of 1."""
        wide_positions = {"LB", "RB", "LWB", "RWB", "LM", "RM", "LW", "RW"}

        for pos in wide_positions:
            count = positions.count(pos)
            if count > MAX_WIDE_PER_POSITION:
                logger.error(
                    "Tactic validation failed: Too many players in wide position %s (%d). Maximum allowed is 1.",
                    pos,
                    count,
                )
                raise SquadFileValidationError(
                    f"Tactic validation failed: Too many players in wide position {pos} ({count}). Maximum allowed is 1."  # noqa: E501
                )
        return True

    def central_position_limit_check(self, positions: list[str]) -> bool:
        """Check that no specific central position exceeds the maximum limit of 3."""
        central_positions = {"CB", "CDM", "CM", "CAM", "CF", "ST"}

        for pos in central_positions:
            count = positions.count(pos)
            if count > MAX_CENTRAL_PER_POSITION:
                logger.error(
                    "Tactic validation failed: Too many players in central position %s (%d). Maximum allowed is 3.",
                    pos,
                    count,
                )
                raise SquadFileValidationError(
                    f"Tactic validation failed: Too many players in central position {pos} ({count}). Maximum allowed is 3."  # noqa: E501
                )
        return True

    def horizontal_position_limit_check(self, positions: list[str]) -> bool:
        """Check that no horizontal depth line exceeds its maximum allowed players."""
        for line_name, (line_positions, max_allowed) in DEPTH_LINES.items():
            count = sum(pos in line_positions for pos in positions)
            if count > max_allowed:
                logger.error(
                    "Tactic validation failed: Too many players on the %s line (%d). Maximum allowed is %d.",
                    line_name,
                    count,
                    max_allowed,
                )
                raise SquadFileValidationError(
                    f"Tactic validation failed: Too many players on the {line_name} line ({count}). Maximum allowed is {max_allowed}."  # noqa: E501
                )
        return True

    def load_squad(self, data_handler: DataHandler, validated_data: dict) -> dict:
        """Load the squad data and resolve player names to their full profiles."""
        tactic_slots = validated_data.get("tactic", [])
        player_names = validated_data.get("players", [])
        available_candidates = []
        unresolved_names = []

        for full_name in player_names:
            if full_name is None or not isinstance(full_name, str):
                logger.warning("Invalid player name entry: %s. Skipping.", full_name)
                continue
            clean_name = full_name.strip()
            player_profile = data_handler.playerNameIndex.get(clean_name)
            if player_profile:
                available_candidates.append(player_profile)
            else:
                logger.warning("Player '%s' not found in database registry.", clean_name)
                unresolved_names.append(clean_name)
        logger.info(
            "Squad loaded successfully. Resolved %d/%d players.",
            len(available_candidates),
            len(player_names),
        )
        return {
            "tactic": tactic_slots,
            "candidates": available_candidates,
            "missing_players": unresolved_names,
        }

    def __str__(self) -> str:
        """Return a string representation of the SquadLoader."""
        return f"SquadLoader(squad_path='{self.squad_path}')"


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
