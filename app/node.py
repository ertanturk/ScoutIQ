"""Defines the Node class representing a player node on the tactical pitch."""

COLOR_MAP: dict[tuple, str] = {
    ("GK",): "#eab308",  # Goalkeeper: Vibrant Gold
    ("LB", "CB", "RB"): "#3b82f6",  # Defense: Solid Royal Blue
    ("LWB", "CDM", "RWB"): "#06b6d4",  # Defensive Midfield: Tech Cyan
    ("LM", "CM", "RM"): "#10b981",  # Midfield: Mint/Emerald Green
    ("LW", "CAM", "RW"): "#f97316",  # Attacking Midfield: Energy Orange
    ("CF", "ST"): "#f43f5e",  # Forward: Crimson Rose
}

WIDE_LEFT = {"LB", "LWB", "LM", "LW"}
WIDE_RIGHT = {"RB", "RWB", "RM", "RW"}

DEPTH_Y_MAPPING = [
    ({"LB", "CB", "RB"}, 0.75),  # Defense
    ({"LWB", "CDM", "RWB"}, 0.60),  # Defensive Midfield
    ({"LM", "CM", "RM"}, 0.45),  # Midfield
    ({"LW", "CAM", "RW"}, 0.30),  # Attacking Midfield
    ({"CF", "ST"}, 0.15),  # Forward
]


class Node:
    """Represents a player node UI element on the tactical pitch."""

    def __init__(self, position: str, x: float, y: float, slot_index: int = -1, player_name: str | None = None) -> None:
        self.position = position
        self.color = COLOR_MAP.get(tuple(pos for pos in COLOR_MAP if position in pos))
        self.x = x  # Relative X coordinate (0.0 to 1.0)
        self.y = y  # Relative Y coordinate (0.0 to 1.0)
        self.slot_index = slot_index
        self.player_name = player_name

    def __str__(self) -> str:
        """Provide a human-readable string representation of the Node instance."""
        return f"Node(position='{self.position}', x={self.x}, y={self.y}), slot={self.slot_index}"


class PitchLayout:
    """Generates dynamic coordinates for tactic formations."""

    @classmethod
    def generate_nodes(cls, squad_state: list[dict]) -> list[Node]:
        """Generate a list of Node instances calculated from the current squad state."""
        nodes = []

        gk_state = next((s for s in squad_state if s["required_position"] == "GK"), None)
        if gk_state:
            nodes.append(Node("GK", 0.5, 0.90, gk_state["slot_index"], gk_state["assigned_player"]))

        # Process each horizontal depth line
        for band_positions, y_coord in DEPTH_Y_MAPPING:
            line_states = [s for s in squad_state if s["required_position"] in band_positions]
            if not line_states:
                continue

            lefts = [s for s in line_states if s["required_position"] in WIDE_LEFT]
            rights = [s for s in line_states if s["required_position"] in WIDE_RIGHT]
            centers = [
                s
                for s in line_states
                if s["required_position"] not in WIDE_LEFT and s["required_position"] not in WIDE_RIGHT
            ]

            # Anchor wide players to the flanks
            nodes.extend(
                Node(s["required_position"], 0.15, y_coord, s["slot_index"], s["assigned_player"]) for s in lefts
            )
            nodes.extend(
                Node(s["required_position"], 0.85, y_coord, s["slot_index"], s["assigned_player"]) for s in rights
            )

            # Space central players dynamically
            center_count = len(centers)
            if center_count == 1:
                nodes.append(
                    Node(
                        centers[0]["required_position"],
                        0.5,
                        y_coord,
                        centers[0]["slot_index"],
                        centers[0]["assigned_player"],
                    )
                )
            elif center_count == 2:  # noqa: PLR2004
                nodes.append(
                    Node(
                        centers[0]["required_position"],
                        0.35,
                        y_coord,
                        centers[0]["slot_index"],
                        centers[0]["assigned_player"],
                    )
                )
                nodes.append(
                    Node(
                        centers[1]["required_position"],
                        0.65,
                        y_coord,
                        centers[1]["slot_index"],
                        centers[1]["assigned_player"],
                    )
                )
            elif center_count == 3:  # noqa: PLR2004
                nodes.append(
                    Node(
                        centers[0]["required_position"],
                        0.25,
                        y_coord,
                        centers[0]["slot_index"],
                        centers[0]["assigned_player"],
                    )
                )
                nodes.append(
                    Node(
                        centers[1]["required_position"],
                        0.50,
                        y_coord,
                        centers[1]["slot_index"],
                        centers[1]["assigned_player"],
                    )
                )
                nodes.append(
                    Node(
                        centers[2]["required_position"],
                        0.75,
                        y_coord,
                        centers[2]["slot_index"],
                        centers[2]["assigned_player"],
                    )
                )

        return nodes
