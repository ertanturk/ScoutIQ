"""Main entry point for the scoutiq package."""

from app.ui import ScoutIQ


def main() -> None:
    """Initialize and run the ScoutIQ application."""
    app = ScoutIQ()
    app.mainloop()


if __name__ == "__main__":
    main()
