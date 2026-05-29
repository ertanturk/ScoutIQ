"""Main entry point for the scoutiq package."""

import tkinter as tk

from app.ui import ScoutIQ
from app.ui_constants import APP_ICON_PATH


def main() -> None:
    """Initialize and run the ScoutIQ application."""
    app = ScoutIQ()

    def _set_linux_icon() -> None:
        photo = tk.PhotoImage(file=APP_ICON_PATH, master=app)
        app.wm_iconphoto(True, photo)  # noqa: FBT003

    app.after(100, _set_linux_icon)
    app.protocol(
        "WM_DELETE_WINDOW",
        lambda: [
            app.image_handler.shutdown(),
            app.image_handler.clear_disk_cache(),
            app.destroy(),
        ],
    )
    app.mainloop()


if __name__ == "__main__":
    main()
