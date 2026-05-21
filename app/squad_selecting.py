"""Module for manual squad selection step-by-step with position slot tracking."""

import json
import logging
from pathlib import Path
from typing import Any, Final

from rich.logging import RichHandler

from .data_handler import VALID_POSITIONS, DataHandler
from .exceptions import (
    PlayerNotFoundError,
    SquadAssignmentError,
    SquadSaveError,
    TacticValidationError,
    TemplateNotFoundError,
)

logger = logging.getLogger(__name__)

MAX_SQUAD_SIZE: Final = 11

TACTIC_TEMPLATES: Final[dict[str, list[str]]] = {
    "4-4-2": ["GK", "RB", "CB", "CB", "LB", "RM", "CM", "CM", "LM", "ST", "ST"],
    "4-3-3": ["GK", "RB", "CB", "CB", "LB", "CM", "CDM", "CM", "RW", "ST", "LW"],
    "4-2-3-1": ["GK", "RB", "CB", "CB", "LB", "CDM", "CDM", "RM", "CAM", "LM", "ST"],
    "3-5-2": ["GK", "CB", "CB", "CB", "RWB", "CM", "CDM", "CM", "LWB", "ST", "ST"],
    "5-3-2": ["GK", "RWB", "CB", "CB", "CB", "LWB", "CM", "CM", "CM", "ST", "ST"],
}


class SquadSelector:
    """Manages formation selection and slot tracking for step-by-step player assignment."""

    def __init__(self, data_handler: DataHandler) -> None:
        self.data_handler = data_handler
        self.selected_tactic: list[str] = []
        # None indicates an unfilled slot in the formation
        self.assigned_players: list[str | None] = []

    def set_tactic(self, positions: list[str]) -> bool:
        """Define the formation tactic slots manually."""
        if not positions:
            logger.error("Tactic list cannot be empty.")
            raise TacticValidationError("Tactic list cannot be empty.")
        if len(positions) > MAX_SQUAD_SIZE:
            logger.error(
                "Tactic configuration exceeds maximum size of %d positions. Provided: %d",
                MAX_SQUAD_SIZE,
                len(positions),
            )
            raise TacticValidationError(f"Tactic configuration exceeds maximum size of {MAX_SQUAD_SIZE} positions.")
        invalid_positions = [pos for pos in positions if pos not in VALID_POSITIONS]
        if invalid_positions:
            logger.error(
                "Invalid position labels detected: %s. Valid choices: %s",
                invalid_positions,
                list(VALID_POSITIONS),
            )
            raise TacticValidationError(f"Invalid position labels detected: {invalid_positions}.")
        if positions.count("GK") != 1:
            logger.error("Tactic validation failed: Configuration must include exactly one 'GK'.")
            raise TacticValidationError("Tactic validation failed: Configuration must include exactly one 'GK'.")
        self.selected_tactic = list(positions)
        self.assigned_players = [None] * len(self.selected_tactic)
        logger.info("Tactic layout locked: %s. Ready for slot-tracked assignment.", self.selected_tactic)
        return True

    def set_tactic_from_template(self, template_name: str) -> bool:
        """Apply a predefined formation template."""
        if template_name not in TACTIC_TEMPLATES:
            logger.error(
                "Template '%s' not found. Available templates: %s", template_name, list(TACTIC_TEMPLATES.keys())
            )
            raise TemplateNotFoundError(f"Template '{template_name}' not found.")

        logger.info("Applying template: %s", template_name)
        return self.set_tactic(TACTIC_TEMPLATES[template_name])

    def get_available_slots_for_position(self, position: str) -> list[int]:
        """Return a list of slot indices that match the given position and are currently empty.

        Useful for highlighting where a player can be placed in the UI.
        """
        return [
            index
            for index, required_pos in enumerate(self.selected_tactic)
            if required_pos == position and self.assigned_players[index] is None
        ]

    def assign_player_to_slot(self, slot_index: int, first_name: str, surname: str) -> bool:
        """Assign a single player to a specific slot index after validating position requirements."""
        if not self.selected_tactic:
            logger.error("Cannot assign player. Select a valid tactic layout first.")
            raise SquadAssignmentError("Cannot assign player. Select a valid tactic layout first.")
        if not (0 <= slot_index < len(self.selected_tactic)):
            logger.error(
                "Invalid slot index %d. Active tactic has slots from 0 to %d",
                slot_index,
                len(self.selected_tactic) - 1,
            )
            raise SquadAssignmentError(
                f"Invalid slot index {slot_index}. Active tactic has slots from 0 to {len(self.selected_tactic) - 1}."
            )

        clean_name = f"{first_name.strip()} {surname.strip()}"

        player_profile = self.data_handler.playerNameIndex.get(clean_name)
        if not player_profile:
            logger.error("Player '%s' not found in database registry.", clean_name)
            raise PlayerNotFoundError(f"Player '{clean_name}' not found in database registry.")

        required_position = self.selected_tactic[slot_index]
        player_actual_position = player_profile.get("POSITION")
        if player_actual_position != required_position:
            logger.error(
                "Slot assignment blocked: Slot %d requires a %s, but '%s' is a %s.",
                slot_index,
                required_position,
                clean_name,
                player_actual_position,
            )
            raise SquadAssignmentError(
                f"Slot assignment blocked: Slot {slot_index} requires a {required_position}, but '{clean_name}' is a {player_actual_position}."  # noqa: E501
            )
        if clean_name in self.assigned_players:  # noqa: SIM102
            if self.assigned_players[slot_index] != clean_name:
                logger.error("Player '%s' is already assigned to another slot in the squad.", clean_name)
                raise SquadAssignmentError(f"Player '{clean_name}' is already assigned to another slot in the squad.")
        self.assigned_players[slot_index] = clean_name
        logger.info("Assigned '%s' to slot %d (%s).", clean_name, slot_index, required_position)
        return True

    def clear_slot(self, slot_index: int) -> None:
        """Remove a player assignment from a specific slot index, making it available again."""
        if 0 <= slot_index < len(self.assigned_players):
            self.assigned_players[slot_index] = None

    def get_squad_state(self) -> list[dict[str, Any]]:
        """Return the current selection tracking data to sync with your user interface."""
        state = []
        for i, position in enumerate(self.selected_tactic):
            state.append(
                {
                    "slot_index": i,
                    "required_position": position,
                    "assigned_player": self.assigned_players[i],
                    "is_filled": self.assigned_players[i] is not None,
                }
            )
        return state

    def get_available_templates(self) -> list[str]:
        """Return a list of available tactic template names for the UI."""
        return list(TACTIC_TEMPLATES.keys())

    def save_squad_to_json(self, output_path: str) -> bool:
        """Export the completed squad to a JSON file if all tracked slots are filled."""
        if not self.selected_tactic:
            logger.error("Cannot save squad. Formation layout has not been configured.")
            raise SquadSaveError("Cannot save squad. Formation layout has not been configured.")
        if None in self.assigned_players:
            unfilled_indices = [i for i, val in enumerate(self.assigned_players) if val is None]
            logger.error("Cannot save squad. Unfilled slots remaining at indices: %s", unfilled_indices)
            raise SquadSaveError(f"Cannot save squad. Unfilled slots remaining at indices: {unfilled_indices}")
        squad_config = {
            "tactic": self.selected_tactic,
            "players": self.assigned_players,
        }
        try:
            file_path = Path(output_path)
            with file_path.open(mode="w", encoding="utf-8") as file:
                json.dump(squad_config, file, indent=4, ensure_ascii=False)
            logger.info("Squad layout saved successfully to %s", output_path)
            return True  # noqa: TRY300
        except OSError as exc:
            logger.exception("File error while saving squad JSON configuration.")
            raise SquadSaveError("File error while saving squad JSON configuration.") from exc


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
