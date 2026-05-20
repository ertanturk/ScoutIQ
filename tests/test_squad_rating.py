"""Unit tests for the SquadRating class."""

import logging
from typing import Any

import pytest

from app.squad_rating import POSITION_WEIGHTS, SquadRating


@pytest.fixture
def rating_engine() -> SquadRating:
    """Fixture to provide a clean instance of SquadRating."""
    return SquadRating()


@pytest.fixture
def perfect_player() -> dict[str, Any]:
    """Fixture providing a player profile with maximum values for all metrics."""
    player: dict[str, Any] = {
        "NAME": "John",
        "SURNAME": "Doe",
        "ID": 99,
        "POSITION": "ST",
    }
    for key in POSITION_WEIGHTS["ST"]:
        player[key] = 20
    return player


@pytest.fixture
def baseline_player() -> dict[str, Any]:
    """Fixture providing a player profile with minimum valid metric values."""
    player: dict[str, Any] = {
        "NAME": "Jane",
        "SURNAME": "Smith",
        "ID": 100,
        "POSITION": "GK",
    }
    for key in POSITION_WEIGHTS["GK"]:
        player[key] = 1
    return player


@pytest.mark.parametrize(
    ("position",),  # noqa: PT006
    [
        ("GK",),
        ("CB",),
        ("RB",),
        ("LB",),
        ("RWB",),
        ("LWB",),
        ("CDM",),
        ("CM",),
        ("CAM",),
        ("RM",),
        ("LM",),
        ("RW",),
        ("LW",),
        ("CF",),
        ("ST",),
    ],
)
def test_position_matrix_sums_to_one(position: str) -> None:
    """Verify that every positional layout definition adds up roughly to 1.0."""
    total_weight = sum(POSITION_WEIGHTS[position].values())
    assert pytest.approx(total_weight, rel=1e-5) == 1.0


def test_calculate_position_score_missing_position(rating_engine: SquadRating) -> None:
    """Verify correct standard fallback value behavior on unrecognized positions."""
    dummy_player = {"FINISHING": 10}
    score = rating_engine.calculate_position_score(dummy_player, "XYZ")
    assert score == 1.0


def test_calculate_position_score_perfect_player(rating_engine: SquadRating, perfect_player: dict[str, Any]) -> None:
    """Verify that a player with maximum metrics evaluates to the max range value."""
    score = rating_engine.calculate_position_score(perfect_player, "ST")
    assert pytest.approx(score, rel=1e-5) == 20.0


def test_calculate_position_score_baseline_player(rating_engine: SquadRating, baseline_player: dict[str, Any]) -> None:
    """Verify that a player with lowest metrics evaluates to the lower bound value."""
    score = rating_engine.calculate_position_score(baseline_player, "GK")
    assert pytest.approx(score, rel=1e-5) == 1.0


def test_calculate_position_score_missing_attributes(rating_engine: SquadRating) -> None:
    """Verify that absent player dictionary keys default safely to baseline bounds."""
    empty_player: dict[str, Any] = {}
    score = rating_engine.calculate_position_score(empty_player, "CM")
    assert pytest.approx(score, rel=1e-5) == 1.0


def test_calculate_position_score_string_numbers(rating_engine: SquadRating) -> None:
    """Verify system parsing normalization converts number strings properly."""
    string_player: dict[str, Any] = {
        "TACKLING": "15",
        "MARKING": "15",
        "HEADING": "15",
        "POSITIONING": "15",
    }
    for key in POSITION_WEIGHTS["CB"]:
        if key not in string_player:
            string_player[key] = "15"

    score = rating_engine.calculate_position_score(string_player, "CB")
    assert pytest.approx(score, rel=1e-5) == 15.0


def test_calculate_position_score_corrupt_types(rating_engine: SquadRating, caplog: pytest.LogCaptureFixture) -> None:
    """Verify data resilience logic when intercepting completely corrupt fields."""
    corrupt_player: dict[str, Any] = {
        "FINISHING": "corrupt_data_string",
        "COMPOSURE": None,
    }
    for key in POSITION_WEIGHTS["ST"]:
        if key not in corrupt_player:
            corrupt_player[key] = 10

    with caplog.at_level(logging.WARNING):
        score = rating_engine.calculate_position_score(corrupt_player, "ST")

    assert score < 10.0
    assert any("Invalid data type for attribute" in record.message for record in caplog.records)


@pytest.mark.parametrize(
    ("raw_score", "expected_stars"),
    [
        (1.0, 1.0),
        (20.0, 5.0),
        (10.5, 3.0),
        (15.25, 4.0),
    ],
)
def test_convert_score_to_stars_boundaries(rating_engine: SquadRating, raw_score: float, expected_stars: float) -> None:
    """Verify star conversion distribution scales uniformly across the spectrum."""
    stars = rating_engine.convert_score_to_stars(raw_score)
    assert pytest.approx(stars, abs=0.01) == expected_stars


def test_evaluate_player_for_slot(rating_engine: SquadRating) -> None:
    """Verify the compound display payload outputs complete metadata properties."""
    sample_player: dict[str, Any] = {
        "NAME": "Cristiano",
        "SURNAME": "Ronaldo",
    }
    for key in POSITION_WEIGHTS["ST"]:
        sample_player[key] = 10

    result = rating_engine.evaluate_player_for_slot(sample_player, "ST")

    assert result["player_name"] == "Cristiano Ronaldo"
    assert result["target_position"] == "ST"
    assert "stars" in result
    assert isinstance(result["stars"], float)


def test_evaluate_player_for_slot_missing_names(rating_engine: SquadRating) -> None:
    """Verify blank layout entries handle string spacing normalization safely."""
    anonymous_player: dict[str, Any] = {}
    for key in POSITION_WEIGHTS["GK"]:
        anonymous_player[key] = 10

    result = rating_engine.evaluate_player_for_slot(anonymous_player, "GK")
    assert result["player_name"] == ""
