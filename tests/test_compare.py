"""Unit tests for the Compare class."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from app.compare import Compare
from app.data_handler import DataHandler
from app.exceptions import IncompleteSquadError, PlayerNotFoundError


@pytest.fixture(autouse=True)
def reset_singleton() -> None:
    """Reset the DataHandler singleton before each test."""
    DataHandler._instance = None  # noqa: SLF001


@pytest.fixture
def player_one() -> dict[str, Any]:
    """Player with higher FINISHING/DRIBBLING, lower PACE, and equal STAMINA."""
    return {
        "ID": 1,
        "NAME": "Lionel",
        "SURNAME": "Messi",
        "POSITION": "CAM",
        "PLAYER IMAGE": "messi.png",
        "FINISHING": 19,
        "DRIBBLING": 20,
        "PACE": 14,
        "STAMINA": 10,
    }


@pytest.fixture
def player_two() -> dict[str, Any]:
    """Player with lower FINISHING/DRIBBLING, higher PACE, and equal STAMINA."""
    return {
        "ID": 2,
        "NAME": "Cristiano",
        "SURNAME": "Ronaldo",
        "POSITION": "ST",
        "PLAYER IMAGE": "ronaldo.png",
        "FINISHING": 18,
        "DRIBBLING": 16,
        "PACE": 17,
        "STAMINA": 10,
    }


@pytest.fixture
def player_compare(player_one: dict[str, Any], player_two: dict[str, Any]) -> Compare:
    """Compare instance configured for a head-to-head player comparison."""
    return Compare(player1=player_one, player2=player_two, team1=None, team2=None)


def test_compare_players_p1_wins_attribute(player_compare: Compare) -> None:
    """Player 1 is recorded for every attribute where their value is strictly higher."""
    result = player_compare.compare_players(None, None)
    assert result["FINISHING"] == "Lionel Messi"
    assert result["DRIBBLING"] == "Lionel Messi"


def test_compare_players_p2_wins_attribute(player_compare: Compare) -> None:
    """Player 2 is recorded for every attribute where their value is strictly higher."""
    result = player_compare.compare_players(None, None)
    assert result["PACE"] == "Cristiano Ronaldo"


def test_compare_players_draw(player_compare: Compare) -> None:
    """Equal attribute values produce a 'draw' entry in the report."""
    result = player_compare.compare_players(None, None)
    assert result["STAMINA"] == "draw"


def test_compare_players_skips_identity_fields(player_compare: Compare) -> None:
    """ID, NAME, SURNAME, POSITION and PLAYER IMAGE are never written to the report."""
    result = player_compare.compare_players(None, None)
    for field in Compare._SKIP_FIELDS:  # noqa: SLF001
        assert field not in result


def test_compare_players_all_report_values_are_valid_labels(player_compare: Compare) -> None:
    """Every report value is one of the two player full names or the string 'draw'."""
    result = player_compare.compare_players(None, None)
    valid = {"Lionel Messi", "Cristiano Ronaldo", "draw"}
    assert all(v in valid for v in result.values())


def test_compare_players_winner_label_is_full_name(player_compare: Compare) -> None:
    """Winners are labelled as 'FIRST LAST', not by ID or surname alone."""
    result = player_compare.compare_players(None, None)
    assert "Lionel Messi" in result.values()
    assert "Cristiano Ronaldo" in result.values()


def test_compare_players_non_numeric_attribute_is_silently_skipped() -> None:
    """Attributes that cannot be cast to float are omitted without raising."""
    p1 = {"NAME": "A", "SURNAME": "X", "FINISHING": "bad_value", "PACE": 10}
    p2 = {"NAME": "B", "SURNAME": "Y", "FINISHING": None, "PACE": 8}
    c = Compare(player1=p1, player2=p2, team1=None, team2=None)
    result = c.compare_players(None, None)
    assert "FINISHING" not in result
    assert "PACE" in result


def test_compare_players_report_contains_all_numeric_attributes(player_compare: Compare) -> None:
    """Every numeric field present in both profiles appears in the final report."""
    result = player_compare.compare_players(None, None)
    assert "FINISHING" in result
    assert "DRIBBLING" in result
    assert "PACE" in result
    assert "STAMINA" in result


_ALPHA: dict[str, Any] = {
    "ID": 10,
    "NAME": "Alpha",
    "SURNAME": "One",
    "POSITION": "ST",
    "PLAYER IMAGE": "",
    "FINISHING": 18,
    "PACE": 5,
    "STAMINA": 10,
}
_BETA: dict[str, Any] = {
    "ID": 11,
    "NAME": "Beta",
    "SURNAME": "Two",
    "POSITION": "GK",
    "PLAYER IMAGE": "",
    "FINISHING": 8,
    "PACE": 5,
    "STAMINA": 10,
}
_OPP: dict[str, Any] = {
    "ID": 20,
    "NAME": "Opp",
    "SURNAME": "One",
    "POSITION": "ST",
    "PLAYER IMAGE": "",
    "FINISHING": 14,
    "PACE": 17,
    "STAMINA": 20,
}

_SQUAD_STATE: list[dict[str, Any]] = [
    {"slot_index": 0, "required_position": "ST", "assigned_player": "Alpha One", "is_filled": True},
    {"slot_index": 1, "required_position": "GK", "assigned_player": "Beta Two", "is_filled": True},
]
_OPP_ENTRIES: list[dict[str, str]] = [{"name": "Opp One", "position": "ST"}]


def _make_team_compare(team1_name: str = "My Squad") -> Compare:
    """Return a Compare instance for team tests backed by an in-memory player index."""
    DataHandler._instance = None  # noqa: SLF001
    c = Compare(
        player1=None,
        player2=None,
        team1=_SQUAD_STATE,
        team2={"RIVALS": []},
        team1_name=team1_name,
    )
    c.data_handler.players = [_ALPHA, _BETA, _OPP]
    c.data_handler.playerNameIndex = {
        "Alpha One": _ALPHA,
        "Beta Two": _BETA,
        "Opp One": _OPP,
    }
    return c


def test_compare_teams_team1_wins_attribute() -> None:
    """An attribute with a higher user-squad total is assigned team1_name."""
    c = _make_team_compare()
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    assert result["FINISHING"] == "My Squad"


def test_compare_teams_team2_wins_attribute() -> None:
    """An attribute with a higher opponent total is assigned the opponent team name."""
    c = _make_team_compare()
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    assert result["PACE"] == "RIVALS"


def test_compare_teams_draw() -> None:
    """Equal combined totals for both squads produce a 'draw' entry."""
    c = _make_team_compare()
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    assert result["STAMINA"] == "draw"


def test_compare_teams_raises_on_unfilled_slot() -> None:
    """compare_teams raises ValueError when a squad slot is not filled."""
    squad_with_gap: list[dict[str, Any]] = [
        {"slot_index": 0, "required_position": "ST", "assigned_player": "Alpha One", "is_filled": True},
        {"slot_index": 1, "required_position": "GK", "assigned_player": "Beta Two", "is_filled": False},
    ]
    c = Compare(player1=None, player2=None, team1=squad_with_gap, team2={"OPP": []}, team1_name="Us")
    c.data_handler.players = [_ALPHA, _BETA]
    c.data_handler.playerNameIndex = {"Alpha One": _ALPHA, "Beta Two": _BETA}
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=[]):  # noqa: SIM117
        with pytest.raises(IncompleteSquadError, match="Squad is not filled completely"):
            c.compare_teams()


def test_compare_teams_raises_on_unknown_player_name() -> None:
    """compare_teams raises ValueError when an assigned player name is not in the database."""
    squad_with_unknown: list[dict[str, Any]] = [
        {"slot_index": 0, "required_position": "ST", "assigned_player": "Ghost Player", "is_filled": True},
    ]
    c = Compare(player1=None, player2=None, team1=squad_with_unknown, team2={"OPP": []})
    c.data_handler.players = [_ALPHA]
    c.data_handler.playerNameIndex = {"Alpha One": _ALPHA}
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=[]):  # noqa: SIM117
        with pytest.raises(PlayerNotFoundError, match="No profile found for player"):
            c.compare_teams()


def test_compare_teams_identity_fields_absent_from_report() -> None:
    """ID, NAME, SURNAME, POSITION, and PLAYER IMAGE are never written to the team report."""
    c = _make_team_compare()
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    for field in Compare._SKIP_FIELDS:  # noqa: SLF001
        assert field not in result


def test_compare_teams_custom_team1_name_used_as_winner_label() -> None:
    """The team1_name constructor argument is used as the winner label in the report."""
    c = _make_team_compare(team1_name="FC Scoutastic")
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    assert result["FINISHING"] == "FC Scoutastic"


def test_compare_teams_empty_user_squad_returns_empty_report() -> None:
    """An entirely empty user squad produces an empty team report (no attributes to compare)."""
    c = Compare(player1=None, player2=None, team1=[], team2={"OPP": []})
    c.data_handler.players = [_OPP]
    c.data_handler.playerNameIndex = {"Opp One": _OPP}
    with patch.object(c, "_load_teams", return_value={}), patch.object(c, "_get_team", return_value=_OPP_ENTRIES):
        result = c.compare_teams()
    assert result == {}


def test_load_teams_returns_empty_dict_when_file_missing() -> None:
    """_load_teams returns {} when the configured path does not exist on disk."""
    c = Compare(player1=None, player2=None, team1=None, team2=None)
    c._PATH_TO_TEAMS = "/nonexistent/path/no_teams.json"  # noqa: SLF001
    result = c._load_teams()  # noqa: SLF001
    assert result == {}


def test_load_teams_parses_json_file_correctly(tmp_path: Path) -> None:
    """_load_teams deserialises the teams JSON file and returns the full dict."""
    teams_data: dict[str, Any] = {
        "TEAM_A": [{"name": "Player One", "position": "ST"}],
        "TEAM_B": [{"name": "Player Two", "position": "GK"}],
    }
    teams_file = tmp_path / "teams.json"
    teams_file.write_text(json.dumps(teams_data), encoding="utf-8")

    c = Compare(player1=None, player2=None, team1=None, team2=None)
    c._PATH_TO_TEAMS = str(teams_file)  # noqa: SLF001
    result = c._load_teams()  # noqa: SLF001
    assert result == teams_data


def test_get_team_returns_empty_list_for_unknown_name() -> None:
    """_get_team returns [] when the requested team name is absent from the file."""
    c = Compare(player1=None, player2=None, team1=None, team2=None)
    with patch.object(c, "_load_teams", return_value={"KNOWN_TEAM": []}):
        result = c._get_team("UNKNOWN_TEAM")  # noqa: SLF001
    assert result == []


def test_get_team_returns_correct_player_entries() -> None:
    """_get_team returns the full player-entry list for a valid team name."""
    entries: list[dict[str, str]] = [
        {"name": "Player One", "position": "GK"},
        {"name": "Player Two", "position": "ST"},
    ]
    c = Compare(player1=None, player2=None, team1=None, team2=None)
    with patch.object(c, "_load_teams", return_value={"MY_TEAM": entries}):
        result = c._get_team("MY_TEAM")  # noqa: SLF001
    assert result == entries
