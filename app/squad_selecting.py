"""Module for manual squad selection with position slot tracking."""

import json
import logging
import secrets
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
from .squad_rating import SquadRating
from .tactic_validation import TacticLimitError, validate_tactic_limits

logger = logging.getLogger(__name__)

MAX_SQUAD_SIZE: Final = 11

TACTIC_TEMPLATES: Final[dict[str, list[str]]] = {
    "4-4-2": ["GK", "RB", "CB", "CB", "LB", "RM", "CM", "CM", "LM", "ST", "ST"],
    "4-3-3": ["GK", "RB", "CB", "CB", "LB", "CM", "CDM", "CM", "RW", "ST", "LW"],
    "4-2-3-1": ["GK", "RB", "CB", "CB", "LB", "CDM", "CDM", "RM", "CAM", "LM", "ST"],
    "3-5-2": ["GK", "CB", "CB", "CB", "RWB", "CM", "CDM", "CM", "LWB", "ST", "ST"],
    "5-3-2": ["GK", "RWB", "CB", "CB", "CB", "LWB", "CM", "CM", "CM", "ST", "ST"],
    "4-5-1": ["GK", "RB", "CB", "CB", "LB", "RM", "CM", "CDM", "CM", "LM", "ST"],
    "3-4-3": ["GK", "CB", "CB", "CB", "RM", "CM", "CM", "LM", "RW", "ST", "LW"],
    "4-1-4-1": ["GK", "RB", "CB", "CB", "LB", "CDM", "RM", "CM", "CM", "LM", "ST"],
    "5-4-1": ["GK", "RWB", "CB", "CB", "CB", "LWB", "RM", "CM", "CM", "LM", "ST"],
    "3-6-1": ["GK", "CB", "CB", "CB", "RM", "CM", "CDM", "CM", "LM", "CAM", "ST"],
    "4-2-2-2": ["GK", "RB", "CB", "CB", "LB", "CDM", "CDM", "RM", "LM", "ST", "ST"],
    "4-1-2-1-2": ["GK", "RB", "CB", "CB", "LB", "CDM", "RM", "LM", "CAM", "ST", "ST"],
    "3-4-1-2": ["GK", "CB", "CB", "CB", "RM", "CDM", "CDM", "LM", "CAM", "ST", "ST"],
}

DEPTH_BANDS: Final[list[set[str]]] = [
    {"LB", "CB", "RB"},  # Defense (Line 1)
    {"LWB", "CDM", "RWB"},  # Defensive Midfield (Line 2)
    {"LM", "CM", "RM"},  # Midfield (Line 3)
    {"LW", "CAM", "RW"},  # Attacking Midfield (Line 4)
    {"CF", "ST"},  # Forwards (Line 5)
]


class SquadSelector:
    """Manages formation selection and slot tracking for step-by-step player assignment."""

    TOP_CANDIDATES: Final = 5

    def __init__(self, data_handler: DataHandler) -> None:
        self.data_handler = data_handler
        self.selected_tactic: list[str] = []
        # None indicates an unfilled slot in the formation
        self.assigned_players: list[str | None] = []
        self._squad_rating = SquadRating()
        self._position_candidates_cache: dict[str, list[dict]] = {}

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
        if len(positions) < MAX_SQUAD_SIZE:
            logger.error(
                "Tactic configuration has fewer than %d positions. Provided: %d. Unfilled slots will remain.",
                MAX_SQUAD_SIZE,
                len(positions),
            )
            raise TacticValidationError(
                f"Tactic configuration has fewer than {MAX_SQUAD_SIZE} positions. Provided: {len(positions)}. Unfilled slots will remain."  # noqa: E501
            )
        invalid_positions = [pos for pos in positions if pos not in VALID_POSITIONS]
        if invalid_positions:
            logger.error(
                "Invalid position labels detected: %s. Valid choices: %s",
                invalid_positions,
                list(VALID_POSITIONS),
            )
            raise TacticValidationError(f"Invalid position labels detected: {invalid_positions}.")
        try:
            validate_tactic_limits(positions)
        except TacticLimitError as exc:
            raise TacticValidationError(f"Tactic validation failed: {exc}") from exc
        self.selected_tactic = list(positions)
        self.assigned_players = [None] * len(self.selected_tactic)
        self._position_candidates_cache = {}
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

    def change_slot_position(self, slot_index: int, new_position: str) -> bool:
        """Change the required position for a slot index."""
        if not self.selected_tactic:
            logger.error("Cannot change slot position. Select a valid tactic layout first.")
            raise SquadAssignmentError("Cannot change slot position. Select a valid tactic layout first.")
        if not (0 <= slot_index < len(self.selected_tactic)):
            logger.error(
                "Invalid slot index %d. Active tactic has slots from 0 to %d",
                slot_index,
                len(self.selected_tactic) - 1,
            )
            raise SquadAssignmentError(
                f"Invalid slot index {slot_index}. Active tactic has slots from 0 to {len(self.selected_tactic) - 1}."
            )

        cleaned_position = new_position.strip().upper()
        if cleaned_position not in VALID_POSITIONS:
            logger.error("Invalid position label: %s", cleaned_position)
            raise SquadAssignmentError(f"Invalid position label: {cleaned_position}.")
        if cleaned_position == "GK":
            logger.error("Changing a slot to GK is not allowed.")
            raise SquadAssignmentError("Changing a slot to GK is not allowed.")
        if self.selected_tactic[slot_index] == "GK":
            logger.error("Changing the GK slot is not allowed.")
            raise SquadAssignmentError("Changing the GK slot is not allowed.")
        if cleaned_position == self.selected_tactic[slot_index]:
            return False

        old_position = self.selected_tactic[slot_index]
        new_tactic = list(self.selected_tactic)
        new_tactic[slot_index] = cleaned_position

        try:
            validate_tactic_limits(new_tactic)
        except TacticLimitError as exc:
            logger.exception("Tactic validation failed after position change attempt.")
            raise SquadAssignmentError(f"Position change blocked: {exc}") from exc

        self.selected_tactic = new_tactic

        assigned_player = self.assigned_players[slot_index]
        if assigned_player:
            player_profile = self.data_handler.playerNameIndex.get(assigned_player)
            if player_profile and player_profile.get("POSITION") != cleaned_position:
                self.assigned_players[slot_index] = None
                logger.info(
                    "Cleared assignment for slot %d after position change from %s to %s.",
                    slot_index,
                    old_position,
                    cleaned_position,
                )

        logger.info("Changed slot %d from %s to %s.", slot_index, old_position, cleaned_position)
        return True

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

    def calculate_formation(self, positions: list[str]) -> str:
        """Calculate the formation string (e.g., '4-3-3') based on the provided list of positions."""
        formation_counts = []
        for band in DEPTH_BANDS:
            count = sum(1 for pos in positions if pos in band)
            if count > 0:
                formation_counts.append(str(count))
        return "-".join(formation_counts)

    def get_available_templates(self) -> list[str]:
        """Return a list of available tactic template names for the UI."""
        return list(TACTIC_TEMPLATES.keys())

    def randomize_squad(self) -> None:
        """Randomly assign players to the current tactic slots while respecting position requirements."""
        if not self.selected_tactic:
            logger.error("Cannot randomize squad. Select a valid tactic layout first.")
            raise SquadAssignmentError("Cannot randomize squad. Select a valid tactic layout first.")
        for index, required_position in enumerate(self.selected_tactic):
            candidates = [
                player
                for player in self.data_handler.players
                if player.get("POSITION") == required_position
                and f"{player.get('NAME', '').strip()} {player.get('SURNAME', '').strip()}" not in self.assigned_players
            ]
            if candidates:
                selected_player = secrets.choice(candidates)

                clean_name = f"{selected_player.get('NAME', '').strip()} {selected_player.get('SURNAME', '').strip()}"
                self.assigned_players[index] = clean_name
                logger.info("Randomly assigned '%s' to slot %d (%s).", clean_name, index, required_position)
            else:
                logger.warning(
                    "No available players found for position %s to fill slot %d during randomization.",
                    required_position,
                    index,
                )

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

    def pick_best_players_for_tactic(self) -> None:
        """Assign the best random available players to the current tactic slots while respecting position requirements."""  # noqa: E501
        if not self.selected_tactic:
            logger.error("Cannot pick best players for squad. Select a valid tactic layout first.")
            raise SquadAssignmentError("Cannot pick best players for squad. Select a valid tactic layout first.")

        for slot_index, position in enumerate(self.selected_tactic):
            if self.assigned_players[slot_index] is not None:
                continue

            if position not in self._position_candidates_cache:
                raw_candidates = self.data_handler.filter_players({"POSITION": position})
                evaluated: list[tuple[dict, float]] = [
                    (player, self._squad_rating.evaluate_player_for_slot(player, position)["stars"])
                    for player in raw_candidates
                ]
                evaluated.sort(key=lambda x: x[1], reverse=True)
                self._position_candidates_cache[position] = [p for p, _ in evaluated]
                logger.debug(
                    "Cached %d candidates for position %s.",
                    len(self._position_candidates_cache[position]),
                    position,
                )
            sorted_candidates = self._position_candidates_cache[position]
            available = [
                player
                for player in sorted_candidates
                if f"{player.get('NAME', '').strip()} {player.get('SURNAME', '').strip()}" not in self.assigned_players
            ]
            if not available:
                logger.warning(
                    "No available players for position %s at slot %d. Slot left empty.",
                    position,
                    slot_index,
                )
                continue
            top_n = available[: self.TOP_CANDIDATES]
            selected = secrets.choice(top_n)
            clean_name = f"{selected.get('NAME', '').strip()} {selected.get('SURNAME', '').strip()}"
            self.assigned_players[slot_index] = clean_name
            logger.info(
                "Picked '%s' (top-%d pool) for slot %d (%s).",
                clean_name,
                self.TOP_CANDIDATES,
                slot_index,
                position,
            )


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
