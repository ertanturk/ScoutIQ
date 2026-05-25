"""Centralized tactic validation logic."""

import logging
from typing import Final

logger = logging.getLogger(__name__)

MAX_WIDE_PER_POSITION: Final[int] = 1
MAX_CENTRAL_PER_POSITION: Final[int] = 3

DEPTH_LINES: Final[dict[str, tuple[set[str], int]]] = {
    "Defensive": ({"LB", "CB", "RB"}, 5),
    "Defensive Midfield": ({"LWB", "CDM", "RWB"}, 5),
    "Midfield": ({"LM", "CM", "RM"}, 5),
    "Attacking Midfield": ({"LW", "CAM", "RW"}, 5),
    "Forward": ({"CF", "ST"}, 3),
}


class TacticLimitError(Exception):
    """Exception raised when tactic limits are exceeded."""


def validate_tactic_limits(positions: list[str]) -> bool:
    """Run all positional limit checks on a given tactic layout."""
    _validate_gk_position(positions)
    _wide_positions_limit_check(positions)
    _central_position_limit_check(positions)
    _horizontal_position_limit_check(positions)
    return True


def _wide_positions_limit_check(positions: list[str]) -> None:
    wide_positions = {"LB", "RB", "LWB", "RWB", "LM", "RM", "LW", "RW"}
    for pos in wide_positions:
        count = positions.count(pos)
        if count > MAX_WIDE_PER_POSITION:
            msg = f"Too many players in wide position {pos} ({count}). Maximum allowed is {MAX_WIDE_PER_POSITION}."
            logger.error("Tactic validation failed: %s", msg)
            raise TacticLimitError(msg)


def _central_position_limit_check(positions: list[str]) -> None:
    central_positions = {"CB", "CDM", "CM", "CAM", "CF", "ST"}
    for pos in central_positions:
        count = positions.count(pos)
        if count > MAX_CENTRAL_PER_POSITION:
            msg = (
                f"Too many players in central position {pos} ({count}). Maximum allowed is {MAX_CENTRAL_PER_POSITION}."
            )
            logger.error("Tactic validation failed: %s", msg)
            raise TacticLimitError(msg)


def _horizontal_position_limit_check(positions: list[str]) -> None:
    for line_name, (line_positions, max_allowed) in DEPTH_LINES.items():
        count = sum(pos in line_positions for pos in positions)
        if count > max_allowed:
            msg = f"Too many players on the {line_name} line ({count}). Maximum allowed is {max_allowed}."
            logger.error("Tactic validation failed: %s", msg)
            raise TacticLimitError(msg)


def _validate_gk_position(positions: list[str]) -> None:
    gk_count = positions.count("GK")
    if gk_count != 1:
        msg = f"Tactic must include exactly one GK. Found {gk_count}."
        logger.error("Tactic validation failed: %s", msg)
        raise TacticLimitError(msg)
