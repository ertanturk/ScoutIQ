"""Unit tests for the SquadSelector class."""

import json
import logging
from pathlib import Path  # noqa: TC003
from typing import Any
from unittest.mock import patch

import pytest

from app.data_handler import DataHandler
from app.exceptions import (
    PlayerNotFoundError,
    SquadAssignmentError,
    SquadSaveError,
    TacticValidationError,
    TemplateNotFoundError,
)
from app.squad_selecting import MAX_SQUAD_SIZE, TACTIC_TEMPLATES, SquadSelector


@pytest.fixture(autouse=True)
def reset_singleton() -> None:
    """Reset the DataHandler singleton before each test runs."""
    DataHandler._instance = None  # noqa: SLF001


def make_selector(player_index: dict[str, dict[str, Any]]) -> SquadSelector:
    """Create a SquadSelector backed by a minimal data handler stub."""
    data_handler = DataHandler("fake_path.csv")
    data_handler.players = []
    data_handler.playerIndex = {}
    data_handler.playerNameIndex = dict(player_index)
    return SquadSelector(data_handler)


def test_set_tactic_empty() -> None:
    """Raise an error for empty tactic definitions."""
    selector = make_selector({})

    with pytest.raises(TacticValidationError):
        selector.set_tactic([])


def test_set_tactic_too_many_positions() -> None:
    """Raise an error when tactics exceed the max squad size."""
    selector = make_selector({})
    positions = ["GK"] + ["CB"] * MAX_SQUAD_SIZE

    with pytest.raises(TacticValidationError):
        selector.set_tactic(positions)


def test_set_tactic_invalid_positions() -> None:
    """Raise an error when tactics contain invalid position labels."""
    selector = make_selector({})

    with pytest.raises(TacticValidationError):
        selector.set_tactic(["GK", "INVALID"])


def test_set_tactic_missing_gk() -> None:
    """Raise an error when tactics do not contain exactly one goalkeeper."""
    selector = make_selector({})

    with pytest.raises(TacticValidationError):
        selector.set_tactic(["CB", "ST"])


def test_set_tactic_success(caplog: pytest.LogCaptureFixture) -> None:
    """Accept valid tactics and initialize slot tracking."""
    selector = make_selector({})
    positions = ["GK", "CB", "ST"]

    with caplog.at_level(logging.INFO):
        result = selector.set_tactic(positions)

    assert result is True
    assert selector.selected_tactic == positions
    assert selector.assigned_players == [None] * len(positions)
    assert "Tactic layout locked" in caplog.text


def test_set_tactic_from_template_invalid() -> None:
    """Raise an error for unknown formation templates."""
    selector = make_selector({})

    with pytest.raises(TemplateNotFoundError):
        selector.set_tactic_from_template("invalid-template")


@pytest.mark.parametrize("template_name, expected", list(TACTIC_TEMPLATES.items()))  # noqa: PT006
def test_set_tactic_from_template_applies_template(template_name: str, expected: list[str]) -> None:
    """Apply each known template and initialize matching slots."""
    selector = make_selector({})

    result = selector.set_tactic_from_template(template_name)

    assert result is True
    assert selector.selected_tactic == expected
    assert selector.assigned_players == [None] * len(expected)


def test_set_tactic_from_template_logs(caplog: pytest.LogCaptureFixture) -> None:
    """Log template application and tactic initialization details."""
    selector = make_selector({})

    with caplog.at_level(logging.INFO):
        result = selector.set_tactic_from_template("4-4-2")

    assert result is True
    assert "Applying template: 4-4-2" in caplog.text
    assert "Tactic layout locked" in caplog.text


def test_get_available_slots_for_position_no_tactic() -> None:
    """Return no slots when no tactic is configured."""
    selector = make_selector({})
    assert selector.get_available_slots_for_position("GK") == []


def test_get_available_slots_for_position_tracks_filled_slots() -> None:
    """Exclude filled slots from availability results."""
    selector = make_selector({})
    selector.set_tactic(["GK", "CB", "CB"])

    assert selector.get_available_slots_for_position("CB") == [1, 2]

    selector.assigned_players[1] = "John Doe"
    assert selector.get_available_slots_for_position("CB") == [2]


def test_assign_player_to_slot_without_tactic() -> None:
    """Raise an error when assigning without a tactic."""
    selector = make_selector({"John Doe": {"POSITION": "GK"}})

    with pytest.raises(SquadAssignmentError):
        selector.assign_player_to_slot(0, "John", "Doe")


def test_assign_player_to_slot_invalid_index() -> None:
    """Raise an error when assigning to a non-existent slot index."""
    selector = make_selector({"John Doe": {"POSITION": "GK"}})
    selector.set_tactic(["GK"])

    with pytest.raises(SquadAssignmentError):
        selector.assign_player_to_slot(5, "John", "Doe")


def test_assign_player_to_slot_player_missing() -> None:
    """Raise an error when the player is missing from the registry."""
    selector = make_selector({})
    selector.set_tactic(["GK"])

    with pytest.raises(PlayerNotFoundError):
        selector.assign_player_to_slot(0, "John", "Doe")


def test_assign_player_to_slot_position_mismatch() -> None:
    """Raise an error when the player position mismatches the slot."""
    selector = make_selector({"John Doe": {"POSITION": "CB"}})
    selector.set_tactic(["GK"])

    with pytest.raises(SquadAssignmentError):
        selector.assign_player_to_slot(0, "John", "Doe")


def test_assign_player_to_slot_duplicate_player() -> None:
    """Raise an error when assigning a duplicate player to another slot."""
    selector = make_selector({"John Doe": {"POSITION": "CB"}})
    selector.set_tactic(["GK", "CB", "CB"])

    assert selector.assign_player_to_slot(1, "John", "Doe") is True

    with pytest.raises(SquadAssignmentError):
        selector.assign_player_to_slot(2, "John", "Doe")

    assert selector.assigned_players == [None, "John Doe", None]


def test_assign_player_to_slot_success_and_idempotent() -> None:
    """Allow matching assignments and repeatable re-assignments to same slot."""
    selector = make_selector(
        {
            "Jane Smith": {"POSITION": "GK"},
            "John Doe": {"POSITION": "CB"},
        }
    )
    selector.set_tactic(["GK", "CB"])

    assert selector.assign_player_to_slot(0, " Jane ", " Smith ") is True
    assert selector.assigned_players[0] == "Jane Smith"

    assert selector.assign_player_to_slot(0, "Jane", "Smith") is True
    assert selector.assigned_players[0] == "Jane Smith"


def test_clear_slot_resets_assignment() -> None:
    """Clear assignments when requested and ignore invalid indices."""
    selector = make_selector({})
    selector.set_tactic(["GK"])
    selector.assigned_players[0] = "Jane Smith"

    selector.clear_slot(0)
    assert selector.assigned_players == [None]

    selector.clear_slot(5)
    assert selector.assigned_players == [None]


def test_get_squad_state_returns_metadata() -> None:
    """Return slot state metadata for UI synchronization."""
    selector = make_selector({})
    selector.set_tactic(["GK", "CB"])
    selector.assigned_players[0] = "Jane Smith"

    state = selector.get_squad_state()

    assert state == [
        {
            "slot_index": 0,
            "required_position": "GK",
            "assigned_player": "Jane Smith",
            "is_filled": True,
        },
        {
            "slot_index": 1,
            "required_position": "CB",
            "assigned_player": None,
            "is_filled": False,
        },
    ]


def test_save_squad_to_json_no_tactic() -> None:
    """Raise an error when saving without a configured formation."""
    selector = make_selector({})

    with pytest.raises(SquadSaveError):
        selector.save_squad_to_json("squad.json")


def test_save_squad_to_json_unfilled() -> None:
    """Raise an error when some slots are unfilled."""
    selector = make_selector({})
    selector.set_tactic(["GK", "CB"])

    with pytest.raises(SquadSaveError):
        selector.save_squad_to_json("squad.json")


def test_save_squad_to_json_success(tmp_path: Path) -> None:
    """Persist a filled squad to disk successfully."""
    selector = make_selector(
        {
            "Jane Smith": {"POSITION": "GK"},
            "John Doe": {"POSITION": "CB"},
        }
    )
    selector.set_tactic(["GK", "CB"])
    selector.assign_player_to_slot(0, "Jane", "Smith")
    selector.assign_player_to_slot(1, "John", "Doe")

    output_path = tmp_path / "squad.json"
    result = selector.save_squad_to_json(str(output_path))

    assert result is True
    saved_data = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved_data == {
        "tactic": ["GK", "CB"],
        "players": ["Jane Smith", "John Doe"],
    }


def test_save_squad_to_json_oserror() -> None:
    """Raise an error when the save operation fails."""
    selector = make_selector({})
    selector.set_tactic(["GK"])
    selector.assigned_players[0] = "Jane Smith"

    with patch("app.squad_selecting.Path.open", side_effect=OSError), pytest.raises(SquadSaveError):
        selector.save_squad_to_json("squad.json")
