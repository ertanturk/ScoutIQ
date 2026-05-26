"""User interface module for the ScoutIQ application, built using customtkinter."""

import io
import logging
import threading
import tkinter as tk
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

import customtkinter as ctk
from customtkinter import filedialog
from PIL import Image, ImageTk

from app.data_handler import VALID_POSITIONS, DataHandler
from app.exceptions import (
    DatasetFormatError,
    DatasetNotFoundError,
    DatasetReadError,
    PlayerNotFoundError,
    SquadAssignmentError,
    SquadLoaderError,
    SquadSaveError,
    SquadSelectionError,
)
from app.node import PitchLayout
from app.squad_loader import SquadLoader
from app.squad_rating import SquadRating
from app.squad_selecting import TACTIC_TEMPLATES, SquadSelector
from app.ui_constants import (
    APP_ICON_PATH,
    APP_TITLE,
    AVATAR_SIZE,
    BAD_STAR_COLOUR_TRESHOLD,
    CONTROL_ICON_SIZE,
    CURSOR_DEFAULT,
    CURSOR_HAND,
    DATASET_PATH,
    DEFAULT_FORMATION,
    DICE_ICON_PATH,
    EMPTY_STAR_ICON_PATH,
    FILE_GROUP_BG_COLOR,
    FILE_GROUP_BORDER_COLOR,
    FONT_FAMILY,
    FONT_SIZE_BODY,
    FONT_SIZE_H1,
    FONT_SIZE_H2,
    FONT_SIZE_SMALL,
    FORMATION_LABEL_BG_COLOR,
    FULL_STAR_ICON_PATH,
    HALF_STAR_ICON_PATH,
    HALF_STAR_THRESHOLD,
    IMAGE_FETCH_TIMEOUT_SECONDS,
    LEFT_PANEL_BG_COLOR,
    LOADING_ICON_PATH,
    LOW_RATING_BG_COLOR,
    LOW_RATING_BORDER_COLOR,
    MARKET_VALUE_COLOR,
    MED_STAR_COLOUR_TRESHOLD,
    MIN_PITCH_RENDER_SIZE,
    NODE_BORDER_WIDTH,
    NODE_FONT_BASE,
    NODE_FONT_MAX,
    NODE_FONT_MIN,
    NODE_NAME_OFFSET,
    NODE_NAME_PAD_X,
    NODE_NAME_PAD_Y,
    NODE_RADIUS_BASE,
    NODE_RADIUS_MAX,
    NODE_RADIUS_MIN,
    OPERATION_BUTTON_COLOR,
    OPERATION_BUTTON_HOVER_COLOR,
    PITCH_FALLBACK_COLOR,
    PITCH_IMAGE_PATH,
    PITCH_IMAGE_SIZE,
    RIGHT_PANEL_BG_COLOR,
    ROW_BG_EVEN,
    ROW_BG_ODD,
    ROW_BORDER_COLOR,
    ROW_HOVER_EVEN,
    ROW_HOVER_LOW,
    ROW_HOVER_ODD,
    ROW_PAD_X,
    ROW_PAD_Y,
    SORT_ICON_PATH,
    STAR_IMAGE_SIZE,
    STATUS_ERROR_COLOR,
    SUMMARY_BAR_BG_COLOR,
    SWAP_ICON_PATH,
    TOOLTIP_BG_COLOR,
    TOOLTIP_TEXT_COLOR,
    USER_ICON_PATH,
    WINDOW_CHANGE_BUTTON_COLOR,
    WINDOW_CHANGE_BUTTON_HOVER_COLOR,
    WINDOW_GEOMETRY,
)
from app.ui_helper import (
    _Tooltip,
    apply_avatar_image,
    build_profile_attributes,
    build_profile_container,
    build_profile_header,
    build_profile_top_bar,
    get_color_for_position,
    get_profile_attribute_color,
    is_allowed_image_url,
    prepare_dialog,
    resize_pitch_image,
    show_status,
)

logger = logging.getLogger(__name__)

PlayerImageCallback = Callable[[ctk.CTkImage | None], None]


class ScoutIQ(ctk.CTk):
    """Main application class for the ScoutIQ."""

    def __init__(self, initial_formation: str = DEFAULT_FORMATION) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(WINDOW_GEOMETRY)
        ctk.set_appearance_mode("dark")

        self.current_formation: str = initial_formation

        self.data_handler: DataHandler = DataHandler(DATASET_PATH)
        self.squad_selector: SquadSelector = SquadSelector(self.data_handler)
        self.squad_rating: SquadRating = SquadRating()

        self.pitch_base_image: Image.Image | None = None
        self.pitch_image_tk: ImageTk.PhotoImage | None = None
        self._last_pitch_size: tuple[int, int] = (0, 0)
        self.full_star_img: ctk.CTkImage | None = None
        self.half_star_img: ctk.CTkImage | None = None
        self.empty_star_img: ctk.CTkImage | None = None
        self.sort_icon: ctk.CTkImage | None = None
        self.swap_icon: ctk.CTkImage | None = None
        self.user_icon: ctk.CTkImage | None = None
        self.loading_icon: ctk.CTkImage | None = None
        self.dice_icon: ctk.CTkImage | None = None
        self.app_icon: ImageTk.PhotoImage | None = None

        self.player_image_cache: dict[str, ctk.CTkImage] = {}
        self.player_image_tasks: set[str] = set()
        self.avatar_image_refs: dict[ctk.CTkLabel, ctk.CTkImage] = {}
        self.list_rows: list[tk.Widget] = []
        self.sort_by_rating: bool = False

        self._initialize_dataset()
        self._load_images()

        self.build_header()
        self.build_main_layout()
        self._apply_tactic(initial_formation)

    def _initialize_dataset(self) -> None:
        """Load the dataset via DataHandler."""
        dataset_path = Path(DATASET_PATH)
        if dataset_path.exists():
            try:
                self.data_handler.load_dataset()
            except (DatasetFormatError, DatasetNotFoundError, DatasetReadError) as exc:
                logger.warning("Failed to load dataset: %s", exc)
        else:
            logger.warning("Dataset not found at %s", DATASET_PATH)

    def _load_images(self) -> None:  # noqa: C901
        """Load and prepare image assets for the application, handling any missing files gracefully."""
        pitch_path = Path(PITCH_IMAGE_PATH)
        if pitch_path.exists():
            try:
                self.pitch_base_image = Image.open(pitch_path)
                pitch_img = self.pitch_base_image.resize(PITCH_IMAGE_SIZE)
                self.pitch_image_tk = ImageTk.PhotoImage(pitch_img)
            except OSError as exc:
                logger.warning("Failed to load pitch image: %s", exc)

        star_size = STAR_IMAGE_SIZE
        if Path(FULL_STAR_ICON_PATH).exists():
            self.full_star_img = ctk.CTkImage(light_image=Image.open(FULL_STAR_ICON_PATH), size=star_size)
        if Path(HALF_STAR_ICON_PATH).exists():
            self.half_star_img = ctk.CTkImage(light_image=Image.open(HALF_STAR_ICON_PATH), size=star_size)
        if Path(EMPTY_STAR_ICON_PATH).exists():
            self.empty_star_img = ctk.CTkImage(light_image=Image.open(EMPTY_STAR_ICON_PATH), size=star_size)

        control_icon_size = CONTROL_ICON_SIZE
        if Path(SORT_ICON_PATH).exists():
            self.sort_icon = ctk.CTkImage(light_image=Image.open(SORT_ICON_PATH), size=control_icon_size)
        if Path(SWAP_ICON_PATH).exists():
            self.swap_icon = ctk.CTkImage(light_image=Image.open(SWAP_ICON_PATH), size=control_icon_size)
        if Path(DICE_ICON_PATH).exists():
            self.dice_icon = ctk.CTkImage(light_image=Image.open(DICE_ICON_PATH), size=control_icon_size)
        if Path(USER_ICON_PATH).exists():
            self.user_icon = ctk.CTkImage(light_image=Image.open(USER_ICON_PATH), size=AVATAR_SIZE)
        if Path(LOADING_ICON_PATH).exists():
            self.loading_icon = ctk.CTkImage(light_image=Image.open(LOADING_ICON_PATH), size=AVATAR_SIZE)

        if Path(APP_ICON_PATH).exists():
            try:
                self.app_icon = ImageTk.PhotoImage(Image.open(APP_ICON_PATH))
            except OSError as exc:
                logger.warning("Failed to load app icon: %s", exc)

    def _load_player_image_async(self, url: str, callback: PlayerImageCallback) -> None:
        """Fetch player image from URL in the background and call back on UI thread."""
        if url in self.player_image_cache:
            callback(self.player_image_cache[url])
            return
        if url in self.player_image_tasks:
            return
        if not is_allowed_image_url(url):
            self._finish_player_image(url, None, callback)
            return
        self.player_image_tasks.add(url)

        def worker() -> None:
            if not is_allowed_image_url(url):
                self.after(0, lambda: self._finish_player_image(url, None, callback))
                return
            try:
                request = urllib.request.Request(  # noqa: S310
                    url,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(  # noqa: S310   # nosec: C901
                    request,
                    timeout=IMAGE_FETCH_TIMEOUT_SECONDS,
                ) as response:
                    data = response.read()
                self.after(0, lambda: self._create_player_image(url, data, callback))
            except OSError, urllib.error.URLError, ValueError:
                self.after(0, lambda: self._finish_player_image(url, None, callback))

        threading.Thread(target=worker, daemon=True).start()

    def _load_large_player_image_async(self, url: str, callback: PlayerImageCallback) -> None:
        """Fetch player image from URL in the background and scale it up for the profile view."""
        if not is_allowed_image_url(url):
            callback(None)
            return

        def worker() -> None:
            if not is_allowed_image_url(url):
                self.after(0, lambda: callback(None))
                return
            try:
                request = urllib.request.Request(  # noqa: S310
                    url,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(  # noqa: S310  # nosec: C901
                    request,
                    timeout=IMAGE_FETCH_TIMEOUT_SECONDS,
                ) as response:
                    data = response.read()

                def ui_thread() -> None:
                    try:
                        pil_image = Image.open(io.BytesIO(data)).convert("RGBA")
                        ctk_image = ctk.CTkImage(
                            light_image=pil_image,
                            dark_image=pil_image,
                            size=(100, 100),
                        )
                        callback(ctk_image)
                    except OSError, ValueError:
                        callback(None)

                self.after(0, ui_thread)
            except OSError, urllib.error.URLError, ValueError:
                self.after(0, lambda: callback(None))

        threading.Thread(target=worker, daemon=True).start()

    def _create_player_image(self, url: str, data: bytes, callback: PlayerImageCallback) -> None:
        """Create a Tk-compatible image on the UI thread."""
        try:
            pil_image = Image.open(io.BytesIO(data)).convert("RGBA")
            ctk_image = ctk.CTkImage(
                light_image=pil_image,
                dark_image=pil_image,
                size=AVATAR_SIZE,
            )
            self.player_image_cache[url] = ctk_image
            self._finish_player_image(url, ctk_image, callback)
        except OSError, ValueError:
            self._finish_player_image(url, None, callback)

    def _finish_player_image(self, url: str, image: ctk.CTkImage | None, callback: PlayerImageCallback) -> None:
        """Finalize async image load and update the UI."""
        self.player_image_tasks.discard(url)
        callback(image)

    def build_header(self) -> None:
        """Construct the header section with title, grouped tactical and file action buttons."""
        self.header_frame: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=20, pady=(20, 4))

        self.title_label: ctk.CTkLabel = ctk.CTkLabel(
            self.header_frame, text="ScoutIQ", font=(FONT_FAMILY, FONT_SIZE_H1, "bold")
        )
        self.title_label.pack(side="left")

        file_group: ctk.CTkFrame = ctk.CTkFrame(
            self.header_frame,
            fg_color=FILE_GROUP_BG_COLOR,
            border_width=1,
            border_color=FILE_GROUP_BORDER_COLOR,
            corner_radius=8,
        )
        file_group.pack(side="right", padx=(8, 0))

        self.btn_save: ctk.CTkButton = ctk.CTkButton(
            file_group,
            text="Save Tactic",
            fg_color=OPERATION_BUTTON_COLOR,
            text_color="white",
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            command=self._save_tactic_file,
        )
        self.btn_save.pack(side="right", padx=6, pady=6)
        _Tooltip(self.btn_save, "Save current squad to a JSON file")

        self.btn_load: ctk.CTkButton = ctk.CTkButton(
            file_group,
            text="Load Tactic",
            fg_color=OPERATION_BUTTON_COLOR,
            text_color="white",
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            command=self._load_tactic_file,
        )
        self.btn_load.pack(side="right", padx=(6, 0), pady=6)
        _Tooltip(self.btn_load, "Load a squad from a JSON file")

        tactic_group: ctk.CTkFrame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        tactic_group.pack(side="right", padx=(0, 6))

        self.btn_stats: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Team Stats",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_team_statistics,
        )
        self.btn_stats.pack(side="right", padx=4)
        _Tooltip(self.btn_stats, "View average squad attribute ratings")
        self.btn_change: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Change Tactic",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_tactic_dialog,
        )
        self.btn_change.pack(side="right", padx=4)
        _Tooltip(self.btn_change, "Select a formation preset")

        self.btn_search: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Search Player",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_search_placeholder,
        )
        self.btn_search.pack(side="right", padx=4)
        _Tooltip(self.btn_search, "Search for players across the dataset")

        self.btn_view: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Tactic View",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_tactical_view,
        )
        self.btn_view.pack(side="right", padx=4)
        _Tooltip(self.btn_view, "Return focus to the main tactical view")

        self.status_label: ctk.CTkLabel = ctk.CTkLabel(
            self,
            text="",
            height=18,
            anchor="w",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
        )
        self.status_label.pack(fill="x", padx=20, pady=(0, 6))

    def _open_team_statistics(self) -> None:
        """Open a dialog to display average team statistics."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Team Statistics")
        dialog.geometry("350x500")
        prepare_dialog(dialog, self)

        squad_state = self.squad_selector.get_squad_state()
        assigned_names = [s["assigned_player"] for s in squad_state if s["assigned_player"]]

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=12)

        if not assigned_names:
            ctk.CTkLabel(scroll, text="No players assigned to the squad.", text_color="#6b7a8d").pack(pady=20)
            return
        squad_players = [
            self.data_handler.playerNameIndex[name]
            for name in assigned_names
            if name in self.data_handler.playerNameIndex
        ]

        stats = self.squad_rating.calculate_squad_attribute_star_ratings(squad_players)
        lowest_ratings = sorted(stats.items(), key=lambda item: item[1])
        lowest_three = lowest_ratings[:3]
        lowest_keys = {item[0] for item in lowest_three}

        for attr, rating in stats.items():
            is_low = attr in lowest_keys
            row_bg = LOW_RATING_BG_COLOR if is_low else "transparent"
            row_border = 1 if is_low else 0
            row = ctk.CTkFrame(
                scroll,
                fg_color=row_bg,
                border_width=row_border,
                border_color=LOW_RATING_BORDER_COLOR if is_low else "None",
            )
            row.pack(fill="x", pady=2, padx=2)

            ctk.CTkLabel(row, text=attr, font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(side="left", padx=5)

            # Using existing _build_stars_frame method
            self._build_stars_frame(row, rating).pack(side="right", padx=5, pady=2)

    def build_main_layout(self) -> None:
        """Construct the main content area with a two-column layout for the pitch and squad list."""
        self.main_container: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.main_container.grid_columnconfigure(0, weight=1)
        self.main_container.grid_columnconfigure(1, weight=1)
        self.main_container.grid_rowconfigure(0, weight=1)

        self.build_left_div()
        self.build_right_div()

    def build_left_div(self) -> None:
        """Construct the left panel containing the pitch image and formation label."""
        self.left_div: ctk.CTkFrame = ctk.CTkFrame(
            self.main_container,
            fg_color=LEFT_PANEL_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        self.left_div.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.pitch_canvas: tk.Canvas = tk.Canvas(
            self.left_div,
            width=PITCH_IMAGE_SIZE[0],
            height=PITCH_IMAGE_SIZE[1],
            highlightthickness=0,
            bg=PITCH_FALLBACK_COLOR,
        )
        self.pitch_canvas.pack(fill="both", expand=True)
        self.pitch_canvas.bind("<Configure>", self._on_pitch_resize)

        self.formation_label: ctk.CTkLabel = ctk.CTkLabel(
            self.left_div,
            text=f"Formation: {self.current_formation}",
            fg_color=FORMATION_LABEL_BG_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            corner_radius=4,
            padx=10,
            pady=5,
        )
        self.formation_label.place(x=15, y=15)

    def update_formation(self, new_formation: str) -> None:
        """Update the current formation and refresh the formation label text."""
        self.current_formation = new_formation
        self.formation_label.configure(text=f"Formation: {self.current_formation}")

    def _on_pitch_resize(self, event: tk.Event) -> None:
        """Handle canvas resizing to keep the pitch background crisp."""
        new_size = (max(10, int(event.width)), max(10, int(event.height)))
        if new_size == self._last_pitch_size:
            return
        self._last_pitch_size = new_size
        if self.pitch_base_image:
            pitch_image = resize_pitch_image(self.pitch_base_image, *new_size)
            if pitch_image:
                self.pitch_image_tk = pitch_image
        if self.squad_selector.selected_tactic:
            self._draw_pitch_nodes()

    def build_right_div(self) -> None:
        """Construct the right panel containing the squad list and related controls."""
        self.right_div: ctk.CTkFrame = ctk.CTkFrame(
            self.main_container,
            fg_color=RIGHT_PANEL_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        self.right_div.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        self.squad_view_frame: ctk.CTkFrame = ctk.CTkFrame(self.right_div, fg_color="transparent")
        self.squad_view_frame.pack(fill="both", expand=True)

        self.profile_view_frame: ctk.CTkFrame | None = None

        self.right_header: ctk.CTkFrame = ctk.CTkFrame(self.squad_view_frame, fg_color="transparent")
        self.right_header.pack(fill="x", padx=15, pady=15)

        ctk.CTkLabel(self.right_header, text="Squad", font=(FONT_FAMILY, FONT_SIZE_H2)).pack(side="left")

        self.btn_random: ctk.CTkButton = ctk.CTkButton(
            self.right_header,
            text="",
            image=self.dice_icon,
            width=30,
            fg_color="transparent",
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._handle_randomize,
        )
        self.btn_random.pack(side="right", padx=(4, 0))
        _Tooltip(self.btn_random, "Randomly fill empty slots")

        self.filter_btn: ctk.CTkButton = ctk.CTkButton(
            self.right_header,
            text="",
            image=self.sort_icon,
            width=30,
            fg_color="transparent",
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._toggle_sort_by_rating,
        )
        self.filter_btn.pack(side="right")
        _Tooltip(self.filter_btn, "Sort squad by star rating")

        ctk.CTkFrame(self.squad_view_frame, height=1, fg_color=WINDOW_CHANGE_BUTTON_COLOR).pack(fill="x")

        self.list_div: ctk.CTkScrollableFrame = ctk.CTkScrollableFrame(self.squad_view_frame, fg_color="transparent")
        self.list_div.pack(fill="both", expand=True, padx=5, pady=(10, 0))

        ctk.CTkFrame(self.squad_view_frame, height=1, fg_color=WINDOW_CHANGE_BUTTON_COLOR).pack(fill="x")

        self.summary_bar: ctk.CTkFrame = ctk.CTkFrame(
            self.squad_view_frame,
            fg_color=SUMMARY_BAR_BG_COLOR,
            corner_radius=0,
        )
        self.summary_bar.pack(fill="x", padx=12, pady=12)

        val_container = ctk.CTkFrame(self.summary_bar, fg_color="transparent")
        val_container.pack(side="left", padx=16, pady=12)

        self.total_value_title: ctk.CTkLabel = ctk.CTkLabel(
            val_container,
            text="TOTAL SQUAD VALUE",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=MARKET_VALUE_COLOR,
        )
        self.total_value_title.pack(anchor="w")
        self.total_value_label = ctk.CTkLabel(
            val_container,
            text="—",
            font=(FONT_FAMILY, FONT_SIZE_H2, "bold"),
            text_color="#e8edf3",
        )
        self.total_value_label.pack(anchor="w", pady=(2, 0))

        rating_container = ctk.CTkFrame(self.summary_bar, fg_color="transparent")
        rating_container.pack(side="right", padx=16, pady=12)
        self.avg_rating_title: ctk.CTkLabel = ctk.CTkLabel(
            rating_container,
            text="AVERAGE RATING",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=MARKET_VALUE_COLOR,
        )
        self.avg_rating_title.pack(anchor="e")
        self.avg_rating_label = ctk.CTkLabel(
            rating_container,
            text="—",
            font=(FONT_FAMILY, FONT_SIZE_H2, "bold"),
            text_color=OPERATION_BUTTON_COLOR,
        )
        self.avg_rating_label.pack(anchor="e", pady=(2, 0))

    def update_squad_summary(self, total_value: str, avg_rating: float) -> None:
        """Update the dynamic squad summary statistics in the persistent bottom bar with adaptive coloring."""
        self.total_value_label.configure(text=total_value)

        if avg_rating > 0:
            rating_text = f"{avg_rating:.2f} ★"
            if avg_rating < BAD_STAR_COLOUR_TRESHOLD:
                rating_color = STATUS_ERROR_COLOR
            elif avg_rating < MED_STAR_COLOUR_TRESHOLD:
                rating_color = LOW_RATING_BORDER_COLOR
            else:
                rating_color = OPERATION_BUTTON_COLOR
        else:
            rating_text = "—"
            rating_color = "#e8edf3"  # Default fallback color when empty
        self.avg_rating_label.configure(text=rating_text, text_color=rating_color)

    def _open_tactical_view(self) -> None:
        """Bring the current tactical view to focus."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass
        self._refresh_ui()

    def _open_search_placeholder(self) -> None:
        """Open a placeholder search window for future implementation."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Search Player")
        dialog.geometry("420x200")
        prepare_dialog(dialog, self)

        label = ctk.CTkLabel(
            dialog,
            text="Search UI will be implemented in a future update.",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )
        label.pack(expand=True, padx=20, pady=20)

    def _create_player_row(  # noqa: PLR0915, C901
        self,
        state: dict[str, Any],
        evaluated: dict[str, Any] | None,
        player_data: dict[str, Any] | None,
        is_low: bool,  # noqa: FBT001
        row_index: int,
    ) -> ctk.CTkFrame:
        """Create a single player row in the squad list with position, name, value, and star rating."""
        slot_index = state["slot_index"]
        req_pos = state["required_position"]
        assigned_player = state["assigned_player"]

        row_bg = LOW_RATING_BG_COLOR if is_low else (ROW_BG_EVEN if row_index % 2 == 0 else ROW_BG_ODD)
        row_hover = ROW_HOVER_LOW if is_low else (ROW_HOVER_EVEN if row_index % 2 == 0 else ROW_HOVER_ODD)
        row_border = LOW_RATING_BORDER_COLOR if is_low else ROW_BORDER_COLOR
        row: ctk.CTkFrame = ctk.CTkFrame(
            self.list_div,
            fg_color=row_bg,
            border_width=1,
            border_color=row_border,
        )
        row.pack(fill="x", pady=ROW_PAD_Y, padx=ROW_PAD_X)

        def _on_enter(_event: tk.Event, r: ctk.CTkFrame = row, bg: str = row_hover) -> None:
            if r.winfo_exists():
                r.configure(fg_color=bg)

        def _on_leave(_event: tk.Event, r: ctk.CTkFrame = row, bg: str = row_bg) -> None:
            if r.winfo_exists():
                r.configure(fg_color=bg)

        row.bind("<Enter>", _on_enter)
        row.bind("<Leave>", _on_leave)

        ctk.CTkLabel(
            row,
            text=req_pos,
            fg_color=get_color_for_position(req_pos),
            width=35,
            corner_radius=4,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        ).pack(side="left", padx=(8, 10), pady=ROW_PAD_Y)

        swap_label = ctk.CTkLabel(row, text="", image=self.swap_icon, width=20, height=20)
        swap_label.pack(side="left", padx=(0, 10))
        _Tooltip(swap_label, "Change required position for this slot")

        def open_position_dialog(_event: tk.Event) -> str:
            self._open_position_dialog(slot_index, req_pos)
            return "break"

        swap_label.bind("<Button-1>", open_position_dialog)

        has_player_image = bool(assigned_player and player_data and player_data.get("PLAYER IMAGE"))
        avatar_icon = self.loading_icon if (has_player_image and self.loading_icon) else self.user_icon
        avatar_label = ctk.CTkLabel(
            row,
            text="",
            image=avatar_icon,
            width=AVATAR_SIZE[0],
            height=AVATAR_SIZE[1],
        )
        avatar_label.pack(side="left", padx=(0, 10))

        if assigned_player and evaluated:
            avatar_url = player_data.get("PLAYER IMAGE") if player_data else None
            if avatar_url:
                self._load_player_image_async(
                    avatar_url,
                    lambda img, label=avatar_label: apply_avatar_image(
                        label,
                        img,
                        user_icon=self.user_icon,
                        avatar_image_refs=self.avatar_image_refs,
                    ),
                )
            name_label = ctk.CTkLabel(
                row,
                text=evaluated["player_name"],
                font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                text_color="#e8edf3",
            )
            name_label.pack(side="left")
            stats_frame: ctk.CTkFrame = ctk.CTkFrame(row, fg_color="transparent")
            stats_frame.pack(side="right", padx=(0, 8))

            ctk.CTkLabel(
                stats_frame,
                text=evaluated["market_value"],
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                text_color=MARKET_VALUE_COLOR,
            ).pack(anchor="e")

            stars_frame = self._build_stars_frame(stats_frame, evaluated["stars"])
            stars_frame.pack(anchor="e", pady=(2, 0))

            # Pop open full-screen profile view layout when active row elements are left-clicked
            def open_profile(_event: tk.Event) -> None:
                self._show_player_profile(player_data, evaluated)

            for widget in [row, avatar_label, name_label]:
                widget.bind("<Button-1>", open_profile)
                widget.bind("<Enter>", _on_enter)
                widget.bind("<Leave>", _on_leave)
        else:
            name_label = ctk.CTkLabel(
                row,
                text="Click to assign player",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color="#6b7a8d",
            )
            name_label.pack(side="left")

            def open_assign_dialog(_event: tk.Event) -> None:
                self._open_assign_dialog(slot_index, req_pos)

            for widget in [row, avatar_label, name_label]:
                widget.bind("<Button-1>", open_assign_dialog)
                widget.bind("<Enter>", _on_enter)
                widget.bind("<Leave>", _on_leave)

        return row

    def _open_tactic_dialog(self) -> None:
        """Open a dialog to select a new formation preset."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Select Formation")
        dialog.geometry("300x420")
        prepare_dialog(dialog, self)

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=12)

        for template in TACTIC_TEMPLATES:
            btn = ctk.CTkButton(
                scroll,
                text=template,
                fg_color=WINDOW_CHANGE_BUTTON_COLOR,
                hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
                command=lambda t=template: [self._apply_tactic(t), dialog.destroy()],
            )
            btn.pack(fill="x", pady=4)

    def _apply_tactic(self, tactic_name: str) -> None:
        """Apply a tactic template and refresh UI."""
        try:
            self.squad_selector.set_tactic_from_template(tactic_name)
            self.current_formation = tactic_name
            self._refresh_ui()
        except SquadSelectionError as exc:
            show_status(self.status_label, self.after, f"Failed to apply tactic: {exc}", is_error=True)

    def _load_tactic_file(self) -> None:
        """Prompt user for a JSON file and load squad data."""
        file_path = filedialog.askopenfilename(filetypes=[("JSON Files", "*.json")])
        if not file_path:
            return

        loader = SquadLoader(file_path)
        try:
            validated_data = loader.validate_and_parse_squad_file()
            self.squad_selector.set_tactic(validated_data["tactic"])
            self.current_formation = self._resolve_formation_label()

            for index, full_name in enumerate(validated_data.get("players", [])):
                if full_name:
                    parts = full_name.split(" ", 1)
                    first = parts[0]
                    last = parts[1] if len(parts) > 1 else ""
                    try:
                        self.squad_selector.assign_player_to_slot(index, first, last)
                    except (PlayerNotFoundError, SquadAssignmentError) as exc:
                        logger.info("Skipping player assignment at slot %s: %s", index, exc)
                        continue
            self._refresh_ui()
            show_status(self.status_label, self.after, "Tactic loaded successfully.")
        except (SquadLoaderError, SquadSelectionError) as exc:
            show_status(self.status_label, self.after, f"Failed to parse squad file: {exc}", is_error=True)

    def _save_tactic_file(self) -> None:
        """Prompt user to save the current squad to a JSON file."""
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON Files", "*.json")])
        if not file_path:
            return
        try:
            self.squad_selector.save_squad_to_json(file_path)
            show_status(self.status_label, self.after, "Tactic saved successfully.")
        except SquadSaveError as exc:
            show_status(self.status_label, self.after, f"Save failed: {exc}", is_error=True)

    def _resolve_formation_label(self) -> str:
        """Resolve a human-friendly formation label for the current tactic."""
        positions = self.squad_selector.selected_tactic
        for template_name, template_positions in TACTIC_TEMPLATES.items():
            if positions == template_positions:
                return template_name
        return self.squad_selector.calculate_formation(positions)

    def _toggle_sort_by_rating(self) -> None:
        """Toggle sorting of the squad list by star rating."""
        self.sort_by_rating = not self.sort_by_rating
        self._render_squad_list()

    def _handle_randomize(self) -> None:
        """Trigger squad randomization and refresh UI."""
        if not hasattr(self.squad_selector, "randomize_squad"):
            show_status(self.status_label, self.after, "Randomize is not available in this build.", is_error=True)
            return
        try:
            self.squad_selector.randomize_squad()
            self._refresh_ui()
            show_status(self.status_label, self.after, "Squad randomized successfully.")
        except SquadSelectionError as exc:
            show_status(self.status_label, self.after, f"Randomization failed: {exc}", is_error=True)

    def _refresh_ui(self) -> None:
        """Redraw both the pitch nodes and the squad list based on current state."""
        formation_text = self._resolve_formation_label()
        if formation_text:
            self.update_formation(formation_text)

        self._draw_pitch_nodes()  # Argument removed
        self._render_squad_list()

    def _draw_pitch_nodes(self) -> None:
        """Draw player nodes on the pitch canvas with interactive bindings."""
        self.pitch_canvas.delete("all")
        width = int(self.pitch_canvas.winfo_width() or PITCH_IMAGE_SIZE[0])
        height = int(self.pitch_canvas.winfo_height() or PITCH_IMAGE_SIZE[1])
        if width < MIN_PITCH_RENDER_SIZE or height < MIN_PITCH_RENDER_SIZE:
            width, height = PITCH_IMAGE_SIZE
        width = max(10, width)
        height = max(10, height)

        scale = min(width, height) / 700
        radius = max(NODE_RADIUS_MIN, min(NODE_RADIUS_MAX, int(NODE_RADIUS_BASE * scale)))
        font_size = max(NODE_FONT_MIN, min(NODE_FONT_MAX, int(NODE_FONT_BASE * scale)))
        name_offset = max(int(NODE_NAME_OFFSET * scale), radius + font_size)
        name_pad_x = max(1, int(NODE_NAME_PAD_X * scale))
        name_pad_y = max(1, int(NODE_NAME_PAD_Y * scale))

        if self.pitch_base_image and (width, height) != self._last_pitch_size:
            pitch_image = resize_pitch_image(self.pitch_base_image, width, height)
            if pitch_image:
                self.pitch_image_tk = pitch_image
            self._last_pitch_size = (width, height)

        if self.pitch_image_tk:
            self.pitch_canvas.create_image(width // 2, height // 2, image=self.pitch_image_tk)
        else:
            self.pitch_canvas.create_rectangle(0, 0, width, height, fill=PITCH_FALLBACK_COLOR, outline="")

        squad_state = self.squad_selector.get_squad_state()
        if not squad_state:
            self.pitch_canvas.create_text(
                width // 2,
                height // 2,
                text="No tactic loaded.\nSelect a formation to begin.",
                fill="#6b7a8d",
                font=(FONT_FAMILY, 15),
                justify="center",
            )
            return

        nodes = PitchLayout.generate_nodes(squad_state)

        for node in nodes:
            x, y = node.x * width, node.y * height
            color = get_color_for_position(node.position)
            tag = f"node_{node.slot_index}"

            # Node background circle
            self.pitch_canvas.create_oval(
                x - radius,
                y - radius,
                x + radius,
                y + radius,
                fill=color,
                outline="#ffffff",
                width=NODE_BORDER_WIDTH,
                tags=(tag, "node"),
            )

            # Position text
            self.pitch_canvas.create_text(
                x, y, text=node.position, fill="#ffffff", font=(FONT_FAMILY, font_size, "bold"), tags=(tag, "node")
            )

            # Player name label
            if node.player_name:
                last_name = node.player_name.split()[-1]
                name_id = self.pitch_canvas.create_text(
                    x,
                    y + name_offset,
                    text=last_name,
                    fill="#ffffff",
                    font=(FONT_FAMILY, font_size, "bold"),
                    tags=(tag, "node"),
                )
                bbox = self.pitch_canvas.bbox(name_id)
                if bbox:
                    bg_id = self.pitch_canvas.create_rectangle(
                        bbox[0] - name_pad_x,
                        bbox[1] - name_pad_y,
                        bbox[2] + name_pad_x,
                        bbox[3] + name_pad_y,
                        fill=FORMATION_LABEL_BG_COLOR,
                        outline="",
                        tags=(tag, "node"),
                    )
                    self.pitch_canvas.tag_lower(bg_id, name_id)

            # Bindings for interactivity
            def handle_node_click(_event: tk.Event, idx: int = node.slot_index, pos: str = node.position) -> None:
                self._show_node_menu(_event, idx, pos)

            self.pitch_canvas.tag_bind(tag, "<Button-1>", handle_node_click)
            self.pitch_canvas.tag_bind(tag, "<Button-2>", handle_node_click)
            self.pitch_canvas.tag_bind(tag, "<Button-3>", handle_node_click)
            self.pitch_canvas.tag_bind(tag, "<Enter>", lambda _event: self.pitch_canvas.config(cursor=CURSOR_HAND))
            self.pitch_canvas.tag_bind(tag, "<Leave>", lambda _event: self.pitch_canvas.config(cursor=CURSOR_DEFAULT))

    def _render_squad_list(self) -> None:
        """Render the squad list rows based on current tactic state."""
        for widget in self.list_rows:
            widget.destroy()
        self.list_rows.clear()

        squad_state = self.squad_selector.get_squad_state()
        evaluated_players: list[dict[str, Any]] = []
        entries: list[dict[str, Any]] = []

        if not squad_state:
            placeholder_text = (
                "No tactic loaded yet.\n"
                "Use 'Change Tactic' to pick a formation,\n"
                "or 'Load Tactic' to open a saved squad."
            )
            placeholder = ctk.CTkLabel(
                self.list_div,
                text=placeholder_text,
                text_color="#6b7a8d",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                justify="center",
            )
            placeholder.pack(expand=True, pady=60)
            self.list_rows.append(placeholder)
            self.update_squad_summary("—", 0.0)
            return

        for state in squad_state:
            assigned_player = state["assigned_player"]
            player_data = None
            evaluated = None
            if assigned_player:
                player_data = self.data_handler.playerNameIndex.get(assigned_player, {})
                evaluated = self.squad_rating.evaluate_player_for_slot(player_data, state["required_position"])
                evaluated_players.append(evaluated)
            entries.append({"state": state, "evaluated": evaluated, "player_data": player_data})

        rated_entries = [entry for entry in entries if entry["evaluated"]]
        for entry in rated_entries:
            entry["stars"] = entry["evaluated"]["stars"]

        lowest_entries = sorted(rated_entries, key=lambda e: e["stars"])[:3]
        lowest_slot_indices = {entry["state"]["slot_index"] for entry in lowest_entries}

        if self.sort_by_rating:
            sorted_rated = self.squad_rating.sort_players_by_stars(rated_entries)
            unrated = [entry for entry in entries if not entry["evaluated"]]
            entries = sorted_rated + unrated

        for index, entry in enumerate(entries):
            state = entry["state"]
            evaluated = entry["evaluated"]
            player_data = entry["player_data"]
            is_low = state["slot_index"] in lowest_slot_indices
            row = self._create_player_row(state, evaluated, player_data, is_low, index)
            self.list_rows.append(row)

        total_value = self.squad_rating.total_squad_market_value(evaluated_players)
        avg_rating = self.squad_rating.average_squad_rating(evaluated_players)
        self.update_squad_summary(total_value, avg_rating)

    def _create_player_row(
        self,
        state: dict[str, Any],
        evaluated: dict[str, Any] | None,
        player_data: dict[str, Any] | None,
        is_low: bool,  # noqa: FBT001
        row_index: int,
    ) -> ctk.CTkFrame:
        """Create a single player row in the squad list with position, name, value, and star rating."""
        slot_index = state["slot_index"]
        req_pos = state["required_position"]
        assigned_player = state["assigned_player"]

        row_bg = LOW_RATING_BG_COLOR if is_low else (ROW_BG_EVEN if row_index % 2 == 0 else ROW_BG_ODD)
        row_hover = ROW_HOVER_LOW if is_low else (ROW_HOVER_EVEN if row_index % 2 == 0 else ROW_HOVER_ODD)
        row_border = LOW_RATING_BORDER_COLOR if is_low else ROW_BORDER_COLOR
        row: ctk.CTkFrame = ctk.CTkFrame(
            self.list_div,
            fg_color=row_bg,
            border_width=1,
            border_color=row_border,
        )
        row.pack(fill="x", pady=ROW_PAD_Y, padx=ROW_PAD_X)

        def _on_enter(_event: tk.Event, r: ctk.CTkFrame = row, bg: str = row_hover) -> None:
            if r.winfo_exists():
                r.configure(fg_color=bg)

        def _on_leave(_event: tk.Event, r: ctk.CTkFrame = row, bg: str = row_bg) -> None:
            if r.winfo_exists():
                r.configure(fg_color=bg)

        row.bind("<Enter>", _on_enter)
        row.bind("<Leave>", _on_leave)

        ctk.CTkLabel(
            row,
            text=req_pos,
            fg_color=get_color_for_position(req_pos),
            width=35,
            corner_radius=4,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        ).pack(side="left", padx=(8, 10), pady=ROW_PAD_Y)

        swap_label = ctk.CTkLabel(row, text="", image=self.swap_icon, width=20, height=20)
        swap_label.pack(side="left", padx=(0, 10))
        _Tooltip(swap_label, "Change required position for this slot")

        def open_position_dialog(_event: tk.Event) -> str:
            self._open_position_dialog(slot_index, req_pos)
            return "break"

        swap_label.bind("<Button-1>", open_position_dialog)

        has_player_image = bool(assigned_player and player_data and player_data.get("PLAYER IMAGE"))
        avatar_icon = self.loading_icon if (has_player_image and self.loading_icon) else self.user_icon
        avatar_label = ctk.CTkLabel(
            row,
            text="",
            image=avatar_icon,
            width=AVATAR_SIZE[0],
            height=AVATAR_SIZE[1],
        )
        avatar_label.pack(side="left", padx=(0, 10))

        if assigned_player and evaluated:
            avatar_url = player_data.get("PLAYER IMAGE") if player_data else None
            if avatar_url:
                self._load_player_image_async(
                    avatar_url,
                    lambda img, label=avatar_label: apply_avatar_image(
                        label,
                        img,
                        user_icon=self.user_icon,
                        avatar_image_refs=self.avatar_image_refs,
                    ),
                )
            name_label = ctk.CTkLabel(
                row,
                text=evaluated["player_name"],
                font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                text_color="#e8edf3",
            )
            name_label.pack(side="left")
            stats_frame: ctk.CTkFrame = ctk.CTkFrame(row, fg_color="transparent")
            stats_frame.pack(side="right", padx=(0, 8))

            ctk.CTkLabel(
                stats_frame,
                text=evaluated["market_value"],
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                text_color=MARKET_VALUE_COLOR,
            ).pack(anchor="e")

            stars_frame = self._build_stars_frame(stats_frame, evaluated["stars"])
            stars_frame.pack(anchor="e", pady=(2, 0))
        else:
            name_label = ctk.CTkLabel(
                row,
                text="Click to assign player",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color="#6b7a8d",
            )
            name_label.pack(side="left")

        def open_assign_dialog(_event: tk.Event) -> None:
            self._open_assign_dialog(slot_index, req_pos)

        for widget in [row, avatar_label, name_label]:
            widget.bind("<Button-1>", open_assign_dialog)
            widget.bind("<Enter>", _on_enter)
            widget.bind("<Leave>", _on_leave)

        return row

    def _build_stars_frame(self, parent: ctk.CTkFrame, rating: float) -> ctk.CTkFrame:
        """Construct a horizontal frame containing star icons."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        full_stars = int(rating)
        half_star = (rating - full_stars) >= HALF_STAR_THRESHOLD

        for i in range(5):
            lbl = ctk.CTkLabel(frame, text="")
            if i < full_stars and self.full_star_img:
                lbl.configure(image=self.full_star_img)
            elif i == full_stars and half_star and self.half_star_img:
                lbl.configure(image=self.half_star_img)
            elif self.empty_star_img:
                lbl.configure(image=self.empty_star_img)
            else:
                lbl.configure(text="★" if i < full_stars else "☆", text_color="#f1c40f")
            lbl.pack(side="left")
        return frame

    def _open_position_dialog(self, slot_index: int, current_position: str) -> None:
        """Open a dialog to change the required position for a slot."""
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Change Position ({current_position})")
        dialog.geometry("320x420")
        prepare_dialog(dialog, self)

        header = ctk.CTkFrame(dialog, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 6))

        info = ctk.CTkLabel(
            header,
            text="Select new position",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
        )
        info.pack(side="left")

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        positions = sorted(pos for pos in VALID_POSITIONS if pos != "GK")
        for position in positions:
            state = "disabled" if position == current_position else "normal"
            btn = ctk.CTkButton(
                scroll,
                text=position,
                state=state,
                command=lambda p=position: self._change_slot_position(slot_index, p, dialog),
            )
            btn.pack(fill="x", pady=3)

    def _change_slot_position(self, slot_index: int, new_position: str, dialog: ctk.CTkToplevel) -> None:
        """Apply a new position to a slot and refresh the UI."""
        try:
            changed = self.squad_selector.change_slot_position(slot_index, new_position)
            if changed:
                self._refresh_ui()
            dialog.destroy()
        except SquadAssignmentError as exc:
            show_status(self.status_label, self.after, f"Position change failed: {exc}", is_error=True)

    def _show_node_menu(self, event: tk.Event, slot_index: int, position: str) -> None:
        """Display a unified options menu for a pitch node at the click location."""
        node_menu = tk.Menu(
            self,
            tearoff=0,
            background=TOOLTIP_BG_COLOR,
            foreground=TOOLTIP_TEXT_COLOR,
            activebackground=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            activeforeground="#ffffff",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            bd=1,
            relief="flat",
        )

        # Pull layout properties to check if a valid profile exists
        squad_state = self.squad_selector.get_squad_state()
        slot_state = next((s for s in squad_state if s["slot_index"] == slot_index), None)
        assigned_player = slot_state["assigned_player"] if slot_state else None

        if assigned_player:
            player_data = self.data_handler.playerNameIndex.get(assigned_player, {})
            evaluated = self.squad_rating.evaluate_player_for_slot(player_data, position)
            node_menu.add_command(
                label="View Player Profile", command=lambda: self._show_player_profile(player_data, evaluated)
            )

        node_menu.add_command(
            label="Assign / Change Player", command=lambda: self._open_assign_dialog(slot_index, position)
        )
        node_menu.add_command(
            label="Change Slot Position", command=lambda: self._open_position_dialog(slot_index, position)
        )
        node_menu.tk_popup(event.x_root, event.y_root)

    def _open_assign_dialog(self, slot_index: int, required_position: str) -> None:
        """Open a dialog to search and assign a player to the slot."""
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Assign {required_position}")
        dialog.geometry("420x520")
        prepare_dialog(dialog, self)

        header = ctk.CTkFrame(dialog, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 6))

        info = ctk.CTkLabel(
            header,
            text=f"Search player for {required_position}",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
        )
        info.pack(side="left")

        search_var = ctk.StringVar()
        search_entry = ctk.CTkEntry(dialog, textvariable=search_var, placeholder_text="Type a name...")
        search_entry.pack(fill="x", padx=12, pady=(0, 10))

        status_label = ctk.CTkLabel(dialog, text="", text_color="#f87171")
        status_label.pack(fill="x", padx=12, pady=(0, 8))

        assign_btn = ctk.CTkButton(
            dialog,
            text="Assign typed name",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=lambda: self._assign_player_from_name(slot_index, search_var.get(), dialog, status_label),
        )
        assign_btn.pack(fill="x", padx=12, pady=(0, 10))

        results_frame = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        results_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        def show_empty_message(message: str) -> None:
            for widget in results_frame.winfo_children():
                widget.destroy()
            empty_label = ctk.CTkLabel(results_frame, text=message, text_color="#9aa4b2")
            empty_label.pack(pady=10)

        def execute_search(_event: tk.Event | None = None) -> None:
            query = search_var.get().strip()
            for widget in results_frame.winfo_children():
                widget.destroy()

            if not self.data_handler.players:
                show_empty_message("Dataset not loaded. Check the dataset path.")
                return

            if query:
                results = self.data_handler.search_players_by_name_to_correct_position(query, required_position)
            else:
                results = [
                    player for player in self.data_handler.players if player.get("POSITION") == required_position
                ]

            if not results:
                show_empty_message("No players found for this position.")
                return

            for player in results[:25]:
                name = f"{player.get('NAME', '')} {player.get('SURNAME', '')}".strip()
                btn = ctk.CTkButton(
                    results_frame,
                    text=name,
                    anchor="w",
                    fg_color="transparent",
                    text_color="#ffffff",
                    hover_color=WINDOW_CHANGE_BUTTON_COLOR,
                    command=lambda n=name: self._assign_player_from_name(slot_index, n, dialog),
                )
                btn.pack(fill="x", pady=2)

        def execute_assign_from_entry(_event: tk.Event) -> None:
            self._assign_player_from_name(slot_index, search_var.get(), dialog, status_label)

        search_entry.bind("<KeyRelease>", execute_search)
        search_entry.bind("<Return>", execute_assign_from_entry)
        search_entry.focus_set()
        execute_search()

    def _show_player_profile(self, player_data: dict[str, Any] | None, evaluated: dict[str, Any] | None) -> None:
        """Hide both pitch and squad list views completely to render a flat, full-height compact profile matrix."""
        if not player_data or not evaluated:
            return

        # Hide primary layout panels from viewports
        self.left_div.grid_forget()
        self.right_div.grid_forget()

        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()

        self.full_profile_frame = build_profile_container(self.main_container)
        build_profile_top_bar(self.full_profile_frame, self._close_player_profile)

        def apply_avatar(label: ctk.CTkLabel, img: ctk.CTkImage | None) -> None:
            apply_avatar_image(
                label,
                img,
                user_icon=self.user_icon,
                avatar_image_refs=self.avatar_image_refs,
            )

        build_profile_header(
            self.full_profile_frame,
            player_data,
            evaluated,
            get_position_color=get_color_for_position,
            load_large_image_async=self._load_large_player_image_async,
            apply_avatar_image=apply_avatar,
            user_icon=self.user_icon,
        )
        build_profile_attributes(
            self.full_profile_frame,
            player_data,
            get_attr_color=get_profile_attribute_color,
        )

    def _close_player_profile(self) -> None:
        """Tear down full-screen layout and re-grid original columns back to initial view specs."""
        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()
            self.full_profile_frame = None
        self.left_div.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.right_div.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

    def _open_tactical_view(self) -> None:
        """Bring the current tactical view to focus."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass
        self._close_player_profile()
        self._refresh_ui()

    def _assign_player_from_name(
        self,
        slot_index: int,
        full_name: str,
        dialog: ctk.CTkToplevel,
        status_label: ctk.CTkLabel | None = None,
    ) -> None:
        """Parse the full name, assign to the slot, and close the dialog."""
        clean_name = full_name.strip()
        if not clean_name:
            if status_label:
                status_label.configure(text="Please enter a player name.")
            return
        parts = clean_name.split(" ", 1)
        first = parts[0]
        last = parts[1] if len(parts) > 1 else ""
        try:
            self.squad_selector.assign_player_to_slot(slot_index, first, last)
            self._refresh_ui()
            dialog.destroy()
        except (PlayerNotFoundError, SquadAssignmentError) as exc:
            if status_label:
                status_label.configure(text=str(exc))
            else:
                show_status(self.status_label, self.after, f"Assignment failed: {exc}", is_error=True)


if __name__ == "__main__":
    app = ScoutIQ()
    app.mainloop()
