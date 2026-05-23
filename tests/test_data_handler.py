"""Unit tests for the DataHandler class."""

import logging
from unittest.mock import MagicMock, mock_open, patch

import pytest

from app.data_handler import DataHandler
from app.exceptions import (
    DatasetFormatError,
    DatasetNotFoundError,
    DatasetWriteError,
    InvalidAttributeValueError,
    InvalidFilterCriteriaError,
    InvalidPositionError,
    InvalidUpdateFieldError,
    NoPlayerDataError,
    PlayerNotFoundError,
)

VALID_CSV_DATA: str = """ID,NAME,SURNAME,AGE,POSITION,MARKET VALUE,FINISHING,DRIBBLING,FIRST TOUCH,HEADING,CORNERS,MARKING,CROSSING,PASSING,PENALTY TAKING,FREE KICK TAKING,TECHNIQUE,TACKLING,LONG SHOTS,LONG THROWS,AGGRESSION,BRAVERY,WORK RATE,DECISIONS,DETERMINATION,CONCENTRATION,LEADERSHIP,ANTICIPATION,FLAIR,POSITIONING,COMPOSURE,TEAMWORK,OFF THE BALL,VISION,AGILITY,STAMINA,BALANCE,STRENGTH,PACE,ACCELERATION,NATURAL FITNESS,JUMPING REACH,GOALKEEPING ABILITY,PLAYER IMAGE
1,Fran,Rosales,31,RB,113255026,15,11,13,14,16,16,16,16,10,10,8,9,14,14,8,14,11,9,9,12,12,15,12,9,17,13,9,10,15,16,16,16,15,12,8,17,16,https://img.a.transfermarkt.technology/portrait/header/1-1465832419.jpg
2,Nicolás,Capraro,22,CB,97207137,17,17,15,17,15,18,8,14,11,13,13,13,12,14,17,15,15,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,https://img.a.transfermarkt.technology/portrait/header/2.jpg
"""

INVALID_CSV_DATA: str = """ID,NAME,SURNAME,AGE,POSITION,MARKET VALUE,FINISHING,DRIBBLING,FIRST TOUCH,HEADING,CORNERS,MARKING,CROSSING,PASSING,PENALTY TAKING,FREE KICK TAKING,TECHNIQUE,TACKLING,LONG SHOTS,LONG THROWS,AGGRESSION,BRAVERY,WORK RATE,DECISIONS,DETERMINATION,CONCENTRATION,LEADERSHIP,ANTICIPATION,FLAIR,POSITIONING,COMPOSURE,TEAMWORK,OFF THE BALL,VISION,AGILITY,STAMINA,BALANCE,STRENGTH,PACE,ACCELERATION,NATURAL FITNESS,JUMPING REACH,GOALKEEPING ABILITY,PLAYER IMAGE
invalid_id,Fran,Rosales,31,RB,113255026,15,11,13,14,16,16,16,16,10,10,8,9,14,14,8,14,11,9,9,12,12,15,12,9,17,13,9,10,15,16,16,16,15,12,8,17,16,https://img.a.transfermarkt.technology/portrait/header/1-1465832419.jpg
"""


@pytest.fixture(autouse=True)
def reset_singleton() -> None:
    """Reset the DataHandler singleton before each test runs."""
    DataHandler._instance = None  # noqa: SLF001


@patch("pathlib.Path.exists")
@patch("pathlib.Path.open", new_callable=mock_open, read_data=VALID_CSV_DATA)
def test_load_dataset_success(mock_open_file: MagicMock, mock_exists: MagicMock) -> None:
    """Test successful loading of valid CSV data from memory."""
    mock_exists.return_value = True
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.load_dataset()
    assert len(manager.players) == 2
    assert len(manager.playerIndex) == 2
    # Check data integrity based on the new headers
    assert manager.players[0]["NAME"] == "Fran"
    assert manager.players[0]["SURNAME"] == "Rosales"
    assert manager.playerIndex[2]["AGE"] == 22


@patch("pathlib.Path.exists")
@patch("pathlib.Path.open", new_callable=mock_open, read_data=VALID_CSV_DATA)
def test_load_dataset_already_loaded(
    mock_open_file: MagicMock, mock_exists: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """Test that the method skips loading if data already exists."""
    mock_exists.return_value = True
    manager: DataHandler = DataHandler("fake_path.csv")
    # Pre-fill data to trigger the skip condition
    manager.players = [{"ID": "99", "NAME": "Test", "AGE": "20"}]
    manager.playerIndex = {99: {"ID": "99", "NAME": "Test", "AGE": "20"}}
    with caplog.at_level(logging.WARNING):
        manager.load_dataset()
    assert "Dataset already loaded. Skipping reload." in caplog.text
    assert len(manager.players) == 1


@patch("pathlib.Path.exists")
def test_load_dataset_file_not_found(mock_exists: MagicMock) -> None:
    """Test handling of a missing file."""
    mock_exists.return_value = False
    manager: DataHandler = DataHandler("missing_path.csv")

    with pytest.raises(DatasetNotFoundError):
        manager.load_dataset()


@patch("pathlib.Path.exists")
@patch("pathlib.Path.open", new_callable=mock_open, read_data=INVALID_CSV_DATA)
def test_load_dataset_invalid_data(mock_open_file: MagicMock, mock_exists: MagicMock) -> None:
    """Test handling of a ValueError when ID cannot be cast to an integer."""
    mock_exists.return_value = True
    manager: DataHandler = DataHandler("fake_path.csv")

    with pytest.raises(DatasetFormatError):
        manager.load_dataset()

    assert len(manager.players) == 0


def test_filter_players_empty_criteria(caplog: pytest.LogCaptureFixture) -> None:
    """Test filtering with empty criteria returns all players."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Fran"}, {"NAME": "Nicolás"}]
    with caplog.at_level(logging.INFO):
        result = manager.filter_players({})
    assert len(result) == 2
    assert "No criteria provided for filtering" in caplog.text


def test_search_players_by_name_partial_match() -> None:
    """Return players that match the partial name query."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Cristiano", "SURNAME": "Ronaldo"},
        {"NAME": "Ronaldinho", "SURNAME": "Gaucho"},
        {"NAME": "Lionel", "SURNAME": "Messi"},
    ]

    results = manager.search_players_by_name("ron")
    assert len(results) == 2
    names = [p["NAME"] for p in results]
    assert "Cristiano" in names
    assert "Ronaldinho" in names


def test_search_players_by_name_empty_query() -> None:
    """Return an empty list when the query is empty."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Lionel", "SURNAME": "Messi"}]

    assert manager.search_players_by_name("") == []


def test_filter_players_invalid_keys() -> None:
    """Raise an error when filtering with unrecognized fields."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Fran"}]

    with pytest.raises(InvalidFilterCriteriaError):
        manager.filter_players({"NOT_A_REAL_STAT": 99})


def test_filter_players_invalid_position() -> None:
    """Raise an error when filtering with an invalid position."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Fran", "POSITION": "RB"}]

    with pytest.raises(InvalidPositionError):
        manager.filter_players({"POSITION": "QUARTERBACK"})


def test_filter_players_exact_match() -> None:
    """Test exact match filtering for NAME, SURNAME, or POSITION."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Fran", "SURNAME": "Rosales", "POSITION": "RB"},
        {"NAME": "Nicolás", "SURNAME": "Capraro", "POSITION": "CB"},
    ]
    result = manager.filter_players({"POSITION": "RB"})
    assert len(result) == 1
    assert result[0]["NAME"] == "Fran"


def test_filter_players_numeric_threshold() -> None:
    """Test numeric attributes return players with equal or higher values."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Fran", "FINISHING": 15, "MARKING": 16},
        {"NAME": "Nicolás", "FINISHING": 17, "MARKING": 18},
    ]
    result = manager.filter_players({"FINISHING": 16})
    assert len(result) == 1
    assert result[0]["NAME"] == "Nicolás"


def test_filter_players_mixed_criteria() -> None:
    """Test filtering with both exact match and numeric threshold."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Fran", "POSITION": "RB", "FINISHING": 15},
        {"NAME": "Nicolás", "POSITION": "CB", "FINISHING": 17},
        {"NAME": "Sub", "POSITION": "CB", "FINISHING": 12},
    ]
    result = manager.filter_players({"POSITION": "CB", "FINISHING": 15})
    assert len(result) == 1
    assert result[0]["NAME"] == "Nicolás"


def test_filter_players_no_match() -> None:
    """Test filtering where no players meet the high criteria."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Fran", "FINISHING": 15},
        {"NAME": "Nicolás", "FINISHING": 17},
    ]

    result = manager.filter_players({"FINISHING": 20})

    assert len(result) == 0


def test_filter_players_value_too_high() -> None:
    """Raise an error when a stat value exceeds the max bound."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Fran", "FINISHING": 15}]

    with pytest.raises(InvalidAttributeValueError):
        manager.filter_players({"FINISHING": 25})


def test_filter_players_value_too_low() -> None:
    """Raise an error when a stat value is below the minimum bound."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [{"NAME": "Fran", "FINISHING": 15}]

    with pytest.raises(InvalidAttributeValueError):
        manager.filter_players({"FINISHING": -5})


def test_filter_players_unbounded_fields_allowed() -> None:
    """Test that AGE and MARKET VALUE are exempt from the 1-20 rule."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = [
        {"NAME": "Fran", "AGE": 31, "MARKET VALUE": 113255026},
        {"NAME": "Nicolás", "AGE": 22, "MARKET VALUE": 97207137},
    ]
    result = manager.filter_players({"AGE": 30, "MARKET VALUE": 100000000})
    assert len(result) == 1
    assert result[0]["NAME"] == "Fran"


def test_sort_filter_players_valid_field() -> None:
    """Sort players ascending when a valid sort field is provided."""
    manager: DataHandler = DataHandler("fake_path.csv")
    players = [
        {"NAME": "Fran", "FINISHING": 15},
        {"NAME": "Nicolás", "FINISHING": 17},
        {"NAME": "Sub", "FINISHING": 12},
    ]

    result = manager.sort_filter_players(players, "FINISHING")

    assert result is players
    assert [player["NAME"] for player in result] == ["Sub", "Fran", "Nicolás"]


def test_sort_filter_players_reverse_order() -> None:
    """Sort players descending when reverse=True is provided."""
    manager: DataHandler = DataHandler("fake_path.csv")
    players = [
        {"NAME": "Fran", "FINISHING": 15},
        {"NAME": "Nicolás", "FINISHING": 17},
        {"NAME": "Sub", "FINISHING": 12},
    ]

    result = manager.sort_filter_players(players, "FINISHING", reverse=True)

    assert result is players
    assert [player["NAME"] for player in result] == ["Nicolás", "Fran", "Sub"]


def test_sort_filter_players_invalid_field_no_change() -> None:
    """Leave ordering intact when sort_by is invalid or missing."""
    manager: DataHandler = DataHandler("fake_path.csv")
    players = [
        {"NAME": "Fran", "FINISHING": 15},
        {"NAME": "Nicolás", "FINISHING": 17},
        {"NAME": "Sub", "FINISHING": 12},
    ]

    result = manager.sort_filter_players(players, "UNKNOWN")

    assert result is players
    assert [player["NAME"] for player in result] == ["Fran", "Nicolás", "Sub"]


def test_sort_filter_players_missing_values_default_to_zero() -> None:
    """Sort players with missing fields by treating missing values as zero."""
    manager: DataHandler = DataHandler("fake_path.csv")
    players = [
        {"NAME": "Fran", "FINISHING": 15},
        {"NAME": "Unknown"},
        {"NAME": "Sub", "FINISHING": 12},
    ]

    result = manager.sort_filter_players(players, "FINISHING")

    assert result is players
    assert [player["NAME"] for player in result] == ["Unknown", "Sub", "Fran"]


def test_update_player_info_success() -> None:
    """Test successful player update with mixed valid fields."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "NAME": "Fran", "POSITION": "RB", "AGE": 31, "FINISHING": 15}
    manager.players = [player_data]
    manager.playerIndex = {1: player_data}
    updates = {"POSITION": "CB", "AGE": 32, "FINISHING": 18}
    returned_updates, player_id = manager.update_player_info(1, updates)
    assert returned_updates == updates
    assert player_id == 1
    # Verify the values were updated in the index
    assert manager.playerIndex[1]["POSITION"] == "CB"
    assert manager.playerIndex[1]["AGE"] == 32
    assert manager.playerIndex[1]["FINISHING"] == 18
    # Verify changes reflected in the players list due to shared reference
    assert manager.players[0]["FINISHING"] == 18


def test_update_player_info_player_not_found() -> None:
    """Raise an error when updating a missing player ID."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.playerIndex = {}

    with pytest.raises(PlayerNotFoundError):
        manager.update_player_info(999, {"AGE": 25})


def test_update_player_info_unrecognized_fields() -> None:
    """Raise an error when update fields are unrecognized."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "NAME": "Fran"}
    manager.playerIndex = {1: player_data}

    with pytest.raises(InvalidUpdateFieldError):
        manager.update_player_info(1, {"NOT_A_REAL_FIELD": 10})

    assert "NOT_A_REAL_FIELD" not in manager.playerIndex[1]


def test_update_player_info_invalid_position() -> None:
    """Raise an error when an invalid position string is provided in updates."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "POSITION": "RB"}
    manager.playerIndex = {1: player_data}

    with pytest.raises(InvalidPositionError):
        manager.update_player_info(1, {"POSITION": "QUARTERBACK"})

    assert manager.playerIndex[1]["POSITION"] == "RB"  # Value should remain unchanged


def test_update_player_info_invalid_stat_value_high() -> None:
    """Raise an error when a stat value above 20 is provided."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "FINISHING": 15}
    manager.playerIndex = {1: player_data}

    with pytest.raises(InvalidAttributeValueError):
        manager.update_player_info(1, {"FINISHING": 25})

    assert manager.playerIndex[1]["FINISHING"] == 15


def test_update_player_info_invalid_stat_value_low() -> None:
    """Raise an error when a stat value below 1 is provided."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "FINISHING": 15}
    manager.playerIndex = {1: player_data}

    with pytest.raises(InvalidAttributeValueError):
        manager.update_player_info(1, {"FINISHING": 0})

    assert manager.playerIndex[1]["FINISHING"] == 15


def test_update_player_info_invalid_stat_type() -> None:
    """Raise an error when a non-integer stat attribute type is provided."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "FINISHING": 15}
    manager.playerIndex = {1: player_data}

    with pytest.raises(InvalidAttributeValueError):
        manager.update_player_info(1, {"FINISHING": "eighteen"})

    assert manager.playerIndex[1]["FINISHING"] == 15


def test_update_player_info_unbounded_fields_exempt() -> None:
    """Test that AGE and MARKET VALUE values are exempt from the 1-20 value restrictions."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "AGE": 31, "MARKET VALUE": 113255026}
    manager.playerIndex = {1: player_data}

    updates = {"AGE": 42, "MARKET VALUE": 150000000}
    returned_updates, player_id = manager.update_player_info(1, updates)

    assert returned_updates == updates
    assert manager.playerIndex[1]["AGE"] == 42
    assert manager.playerIndex[1]["MARKET VALUE"] == 150000000


@patch("pathlib.Path.open", new_callable=mock_open)
def test_save_dataset_success(mock_open_file: MagicMock) -> None:
    """Test that dataset saves successfully and applies batch updates."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "NAME": "Fran", "AGE": 31, "POSITION": "RB"}
    manager.players = [player_data]
    manager.playerIndex = {1: player_data}
    # Batch updates to apply at save time
    all_updates = {1: {"AGE": 32, "POSITION": "CB"}}
    manager.save_dataset(all_updates)
    # Verify file was opened for writing
    mock_open_file.assert_called_once_with(mode="w", encoding="utf-8", newline="")
    # Verify that data inside the manager was updated
    assert manager.playerIndex[1]["AGE"] == 32
    assert manager.playerIndex[1]["POSITION"] == "CB"


@patch("pathlib.Path.open", side_effect=OSError)
def test_save_dataset_file_error(mock_open_file: MagicMock) -> None:
    """Raise an error when an OSError occurs during save."""
    manager: DataHandler = DataHandler("fake_path.csv")
    player_data = {"ID": 1, "NAME": "Fran"}
    manager.players = [player_data]
    manager.playerIndex = {1: player_data}

    with pytest.raises(DatasetWriteError):
        manager.save_dataset({})


def test_save_dataset_empty_players() -> None:
    """Raise an error when attempting to save without players."""
    manager: DataHandler = DataHandler("fake_path.csv")
    manager.players = []
    manager.playerIndex = {}

    with pytest.raises(NoPlayerDataError):
        manager.save_dataset({})
