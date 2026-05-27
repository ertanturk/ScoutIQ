"""Compare two players or two teams and generate a report."""

import json
from pathlib import Path
from typing import Any

from .data_handler import DataHandler
from .exceptions import IncompleteSquadError, PlayerNotFoundError


class Compare:
    """Compare two players or two teams and generate a report."""

    _SKIP_FIELDS: frozenset[str] = frozenset({"ID", "NAME", "SURNAME", "POSITION", "PLAYER IMAGE"})
    _PATH_TO_TEAMS: str = "dataset/example_teams.json"
    _PATH_TO_DATASET: str = "dataset/example_dataset.csv"

    def __init__(
        self,
        player1: dict[str, Any] | None,
        player2: dict[str, Any] | None,
        team1: list[dict[str, Any]] | None,
        team2: dict[str, Any] | None,
        team1_name: str = "Your Squad",
    ) -> None:
        if isinstance(player1, dict):
            self.player1 = player1
        if isinstance(player2, dict):
            self.player2 = player2
        self.team1: list[dict[str, Any]] = team1 if isinstance(team1, list) else []
        self.team2: dict[str, Any] = team2 if isinstance(team2, dict) else {}
        self.team1_name = team1_name
        self.data_handler = DataHandler(self._PATH_TO_DATASET)
        if player1 is not None and player2 is not None and team1 is None and team2 is None:
            self.player_report: dict[str, Any] = {}
        else:
            self.team_report: dict[str, Any] = {}

    def compare_players(
        self, player1_override: dict[str, Any] | None, player2_override: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Compare two players and generate a report."""
        if player1_override is None or player2_override is None:
            if self.player1 is None or self.player2 is None:
                return {}
        else:
            self.player1 = player1_override
            self.player2 = player2_override

        p1_name = f"{self.player1.get('NAME', '')} {self.player1.get('SURNAME', '')}".strip()
        p2_name = f"{self.player2.get('NAME', '')} {self.player2.get('SURNAME', '')}".strip()

        for (attr, val1), (_, val2) in zip(self.player1.items(), self.player2.items(), strict=False):
            if attr in self._SKIP_FIELDS:
                continue
            try:
                v1, v2 = float(val1), float(val2)
            except ValueError, TypeError:
                continue
            if v1 > v2:
                self.player_report[attr] = p1_name
            elif v2 > v1:
                self.player_report[attr] = p2_name
            else:
                self.player_report[attr] = "draw"

        return self.player_report

    def compare_teams(self) -> dict[str, Any]:  # noqa: C901
        """Compare two teams and generate a report."""
        self._load_teams()
        if not self.data_handler.players:
            self.data_handler.load_dataset()

        def _pool_from_squad_state(squad_state: list[dict[str, Any]]) -> dict[str, float]:
            pool: dict[str, float] = {}
            for slot in squad_state:
                if not slot.get("is_filled"):
                    raise IncompleteSquadError("Squad is not filled completely.")
                player_name = slot.get("assigned_player", "")
                profile = self.data_handler.playerNameIndex.get(player_name)
                if not profile:
                    raise PlayerNotFoundError(f"No profile found for player: {player_name}")
                for attr, value in profile.items():
                    if attr in self._SKIP_FIELDS:
                        continue
                    try:
                        pool[attr] = pool.get(attr, 0.0) + float(value)
                    except ValueError, TypeError:
                        continue
            return pool

        def _pool_from_json_team(entries: list[dict[str, str]]) -> dict[str, float]:
            pool: dict[str, float] = {}
            for entry in entries:
                full_name = entry.get("name", "").strip()
                profile = self.data_handler.playerNameIndex.get(full_name)
                if not profile:
                    raise PlayerNotFoundError(f"No profile found for player: {full_name}")
                for attr, value in profile.items():
                    if attr in self._SKIP_FIELDS:
                        continue
                    try:
                        pool[attr] = pool.get(attr, 0.0) + float(value)
                    except ValueError, TypeError:
                        continue
            return pool

        pool1 = _pool_from_squad_state(self.team1)
        team2_name = next(iter(self.team2))
        pool2 = _pool_from_json_team(self._get_team(team2_name))
        for (attr, total1), (_, total2) in zip(pool1.items(), pool2.items(), strict=False):
            if total1 > total2:
                self.team_report[attr] = self.team1_name
            elif total2 > total1:
                self.team_report[attr] = team2_name
            else:
                self.team_report[attr] = "draw"

        return self.team_report

    def _load_teams(self) -> dict[str, list[dict[str, str]]]:
        """Load all opponent teams from the teams JSON file."""
        team_dataset_file = Path(self._PATH_TO_TEAMS)
        if not team_dataset_file.exists():
            return {}
        with team_dataset_file.open("r") as f:
            return json.load(f)

    def _get_team(self, team_name: str) -> list[dict[str, str]]:
        """Return the player list for a named team from the teams JSON file."""
        return self._load_teams().get(team_name, [])
