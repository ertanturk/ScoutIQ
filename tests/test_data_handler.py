"""Unit tests for the DataHandler class."""

import logging
from unittest.mock import MagicMock, mock_open, patch

import pytest

# Import the class from your existing file
from app.data_handler import DataHandler

# Main CSV style text stored in the program based on example_dataset.csv
VALID_CSV_DATA: str = """ID,NAME,SURNAME,AGE,POSITION,MARKET VALUE,FINISHING,DRIBBLING,FIRST TOUCH,HEADING,CORNERS,MARKING,CROSSING,PASSING,PENALTY TAKING,FREE KICK TAKING,TECHNIQUE,TACKLING,LONG SHOTS,LONG THROWS,AGGRESSION,BRAVERY,WORK RATE,DECISIONS,DETERMINATION,CONCENTRATION,LEADERSHIP,ANTICIPATION,FLAIR,POSITIONING,COMPOSURE,TEAMWORK,OFF THE BALL,VISION,AGILITY,STAMINA,BALANCE,STRENGTH,PACE,ACCELERATION,NATURAL FITNESS,JUMPING REACH,GOALKEEPING ABILITY,PLAYER IMAGE
1,Fran,Rosales,31,RB,113255026,15,11,13,14,16,16,16,16,10,10,8,9,14,14,8,14,11,9,9,12,12,15,12,9,17,13,9,10,15,16,16,16,15,12,8,17,16,https://img.a.transfermarkt.technology/portrait/header/1-1465832419.jpg
2,Nicolás,Capraro,22,CB,97207137,17,17,15,17,15,18,8,14,11,13,13,13,12,14,17,15,15,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,10,https://img.a.transfermarkt.technology/portrait/header/2.jpg
"""

INVALID_CSV_DATA: str = """ID,NAME,SURNAME,AGE,POSITION,MARKET VALUE,FINISHING,DRIBBLING,FIRST TOUCH,HEADING,CORNERS,MARKING,CROSSING,PASSING,PENALTY TAKING,FREE KICK TAKING,TECHNIQUE,TACKLING,LONG SHOTS,LONG THROWS,AGGRESSION,BRAVERY,WORK RATE,DECISIONS,DETERMINATION,CONCENTRATION,LEADERSHIP,ANTICIPATION,FLAIR,POSITIONING,COMPOSURE,TEAMWORK,OFF THE BALL,VISION,AGILITY,STAMINA,BALANCE,STRENGTH,PACE,ACCELERATION,NATURAL FITNESS,JUMPING REACH,GOALKEEPING ABILITY,PLAYER IMAGE
invalid_id,Fran,Rosales,31,RB,113255026,15,11,13,14,16,16,16,16,10,10,8,9,14,14,8,14,11,9,9,12,12,15,12,9,17,13,9,10,15,16,16,16,15,12,8,17,16,https://img.a.transfermarkt.technology/portrait/header/1-1465832419.jpg
"""


@patch("pathlib.Path.exists")
@patch("pathlib.Path.open", new_callable=mock_open, read_data=VALID_CSV_DATA)
def test_load_dataset_success(
    mock_open_file: MagicMock, mock_exists: MagicMock
) -> None:
    """Test successful loading of valid CSV data from memory."""
    mock_exists.return_value = True
    manager: DataHandler = DataHandler("fake_path.csv")

    manager.load_dataset()

    assert len(manager.players) == 2
    assert len(manager.playerIndex) == 2

    # Check data integrity based on the new headers
    assert manager.players[0]["NAME"] == "Fran"
    assert manager.players[0]["SURNAME"] == "Rosales"
    assert manager.playerIndex[2]["AGE"] == "22"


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
def test_load_dataset_file_not_found(
    mock_exists: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """Test handling of a missing file."""
    mock_exists.return_value = False
    manager: DataHandler = DataHandler("missing_path.csv")

    with caplog.at_level(logging.ERROR):
        manager.load_dataset()

    assert "Dataset file not found at path: missing_path.csv" in caplog.text


@patch("pathlib.Path.exists")
@patch("pathlib.Path.open", new_callable=mock_open, read_data=INVALID_CSV_DATA)
def test_load_dataset_invalid_data(
    mock_open_file: MagicMock, mock_exists: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """Test handling of a ValueError when ID cannot be cast to an integer."""
    mock_exists.return_value = True
    manager: DataHandler = DataHandler("fake_path.csv")

    with caplog.at_level(logging.ERROR):
        manager.load_dataset()

    assert "Data format error while loading dataset." in caplog.text
    assert len(manager.players) == 0
