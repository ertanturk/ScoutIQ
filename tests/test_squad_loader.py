"""Unit tests for the SquadLoader class."""

import json
import logging
from pathlib import Path  # noqa: TC003
from unittest.mock import MagicMock

import pytest

from app.squad_loader import SquadLoader
from app.squad_selecting import TACTIC_TEMPLATES


@pytest.fixture
def mock_data_handler() -> MagicMock:
    """Fixture to create a mock instance of the database handler."""
    handler = MagicMock()
    handler.playerNameIndex = {
        "Virgil Van Dijk": {"ID": 4, "NAME": "Virgil", "SURNAME": "Van Dijk", "POSITION": "CB"},
        "Mohamed Salah": {"ID": 11, "NAME": "Mohamed", "SURNAME": "Salah", "POSITION": "ST"},
        "Alisson Becker": {"ID": 1, "NAME": "Alisson", "SURNAME": "Becker", "POSITION": "GK"},
    }
    return handler


def test_check_squad_file_exist_success(tmp_path: Path) -> None:
    """Test standard file presence checking behavior."""
    test_file = tmp_path / "squad.json"
    test_file.write_text("{}", encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.check_squad_file_exist() is True


def test_check_squad_file_exist_not_found() -> None:
    """Test missing file validation handling."""
    loader = SquadLoader("non_existent_file.json")
    assert loader.check_squad_file_exist() is False


def test_check_squad_file_exist_is_directory(tmp_path: Path) -> None:
    """Test path type constraints validation."""
    loader = SquadLoader(str(tmp_path))
    assert loader.check_squad_file_exist() is False


def test_validate_and_parse_invalid_extension(tmp_path: Path) -> None:
    """Test file format extension verification handling."""
    test_file = tmp_path / "squad.txt"
    test_file.write_text("{}", encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_root_not_dict(tmp_path: Path) -> None:
    """Test structure schema object verification behavior."""
    test_file = tmp_path / "squad.json"
    test_file.write_text(json.dumps(["tactic", "players"]), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_unexpected_keys(tmp_path: Path) -> None:
    """Test key whitelist constraint filtering behavior."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": ["GK"], "players": ["Salah"], "extra_key": "forbidden"}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_invalid_tactic_type(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Reject tactic payloads that are neither lists nor preset names."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": 123, "players": ["Salah"]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    with caplog.at_level(logging.ERROR):
        result = loader.validate_and_parse_squad_file()

    assert result is None
    assert "must be a list of positions or a valid preset string" in caplog.text


def test_validate_and_parse_invalid_tactic_preset(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Reject tactics that reference an unknown preset string."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": "invalid-preset", "players": ["Salah"]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    with caplog.at_level(logging.ERROR):
        result = loader.validate_and_parse_squad_file()

    assert result is None
    assert "not a valid tactic preset" in caplog.text


def test_validate_and_parse_preset_tactic(tmp_path: Path) -> None:
    """Translate tactic presets into positional layouts."""
    template_name = next(iter(TACTIC_TEMPLATES))
    test_file = tmp_path / "squad.json"
    valid_data = {"tactic": template_name, "players": ["Salah"]}
    test_file.write_text(json.dumps(valid_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    result = loader.validate_and_parse_squad_file()

    assert result == {"tactic": TACTIC_TEMPLATES[template_name], "players": ["Salah"]}


def test_validate_and_parse_invalid_position_labels(tmp_path: Path) -> None:
    """Test position registry domain validation constraints."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": ["GK", "XYZ_POSITION"], "players": ["Salah"]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_exceeds_max_positions(tmp_path: Path) -> None:
    """Test configuration sequence sizing boundary thresholds."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": ["CB"] * 12, "players": ["Salah"]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_missing_gk(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Reject tactics that omit a goalkeeper slot."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": ["CB", "ST"], "players": ["Salah"]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    with caplog.at_level(logging.ERROR):
        result = loader.validate_and_parse_squad_file()

    assert result is None
    assert "must include exactly one 'GK'" in caplog.text


def test_validate_and_parse_malformed_players_type(tmp_path: Path) -> None:
    """Test nested text type matching validation controls."""
    test_file = tmp_path / "squad.json"
    bad_data = {"tactic": ["GK"], "players": [12345, None]}
    test_file.write_text(json.dumps(bad_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_corrupt_syntax(tmp_path: Path) -> None:
    """Test parser serialization exceptions isolation processing."""
    test_file = tmp_path / "squad.json"
    test_file.write_text("{ broken raw payload", encoding="utf-8")

    loader = SquadLoader(str(test_file))
    assert loader.validate_and_parse_squad_file() is None


def test_validate_and_parse_success(tmp_path: Path) -> None:
    """Test successful formatting normalization handling loop."""
    test_file = tmp_path / "squad.json"
    valid_data = {"tactic": ["GK", "CB"], "players": ["Salah"]}
    test_file.write_text(json.dumps(valid_data), encoding="utf-8")

    loader = SquadLoader(str(test_file))
    result = loader.validate_and_parse_squad_file()

    assert result == valid_data


def test_load_squad_resolution_mapping(mock_data_handler: MagicMock) -> None:
    """Test record resolution mapping using secondary search indices."""
    loader = SquadLoader("dummy_path.json")

    validated_input = {"tactic": ["GK", "CB"], "players": ["Mohamed Salah", "Virgil Van Dijk ", "Unknown Player"]}

    result = loader.load_squad(mock_data_handler, validated_input)

    assert result["tactic"] == ["GK", "CB"]
    assert len(result["candidates"]) == 2
    assert result["candidates"][0]["NAME"] == "Mohamed"
    assert result["candidates"][1]["NAME"] == "Virgil"
    assert result["missing_players"] == ["Unknown Player"]


def test_string_representation() -> None:
    """Test console diagnostics rendering interface accuracy."""
    loader = SquadLoader("app/squads/tactic.json")
    assert str(loader) == "SquadLoader(squad_path='app/squads/tactic.json')"
