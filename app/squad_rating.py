"""Squad rating logic for the application."""

import json
import logging
from pathlib import Path
from typing import Any, Final

from rich.logging import RichHandler

logger = logging.getLogger(__name__)


def load_position_weights(filepath: str = "dataset/position_weights.json") -> dict[str, dict[str, float]]:
    """Load position weights from a JSON configuration file."""
    try:
        with Path(filepath).open(encoding="utf-8") as file:
            return json.load(file)
    except OSError, json.JSONDecodeError:
        logger.exception("Failed to load position weights from %s", filepath)
        return {}


POSITION_WEIGHTS: Final[dict[str, dict[str, float]]] = load_position_weights()


def _normalize_position_weights() -> None:
    """Normalize the weights for each position to ensure they sum to 1.0."""
    for weights in POSITION_WEIGHTS.values():
        total_weight = sum(weights.values())
        if total_weight <= 0:
            continue
        for attribute in weights:
            weights[attribute] = weights[attribute] / total_weight


_normalize_position_weights()


class SquadRating:
    """Engine responsible for evaluating player ratings based on positional weights."""

    def calculate_position_score(self, player: dict[str, Any], position: str) -> float:
        """Calculate the position score for a player based on their attributes and the position's weights."""
        weights = POSITION_WEIGHTS.get(position)
        if not weights:
            logger.warning("No weights defined for position: %s. Returning score of 1.0.", position)
            return 1.0
        total_score = 0.0
        for attribute, weight in weights.items():
            try:
                attribute_value = float(player.get(attribute, 1))
            except ValueError, TypeError:
                logger.warning("Invalid data type for attribute %s. Defaulting to 1.0.", attribute)
                attribute_value = 1.0
            total_score += attribute_value * weight
        return total_score

    def convert_score_to_stars(self, score: float) -> float:
        """Map a raw attribute score (1-20 range) to a star rating system (1.0 - 5.0)."""
        # Linear normalization formula: (score - min) / (max - min) * (new_max - new_min) + new_min
        star_rating = ((score - 1.0) / (20.0 - 1.0)) * (5.0 - 1.0) + 1.0
        return round(star_rating, 2)

    def evaluate_player_for_slot(self, player: dict[str, Any], position: str) -> dict[str, Any]:
        """Generate positional metrics performance summary for a player."""
        score = self.calculate_position_score(player, position)
        stars = self.convert_score_to_stars(score)

        raw_market_value = int(player.get("MARKET VALUE", 0))
        market_value = self.format_market_value(raw_market_value)
        return {
            "player_name": f"{player.get('NAME', '')} {player.get('SURNAME', '')}".strip(),
            "target_position": position,
            "stars": stars,
            "market_value": market_value,
        }

    def format_market_value(self, raw_value: float) -> str:
        """Format a raw market value into a readable string format (e.g., 180.00m)."""
        try:
            millions = float(raw_value) / 1_000_000
            return f"{millions:.2f}m"  # noqa: TRY300
        except ValueError, TypeError:
            return "0.00m"

    def sort_players_by_stars(self, evaluated_players: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Sort a list of evaluated players by their star rating in descending order."""
        return sorted(evaluated_players, key=lambda x: x["stars"], reverse=True)


if __name__ == "__main__":
    logging.basicConfig(
        level="DEBUG",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)],
    )
