"""Defines the Node class representing a player node on the tactical pitch."""


class Node:
    """Represents a player node UI element on the tactical pitch."""

    def __init__(self, position: str, x: float, y: float) -> None:
        self.position = position
        self.x = x  # Relative X coordinate (0.0 to 1.0)
        self.y = y  # Relative Y coordinate (0.0 to 1.0)
