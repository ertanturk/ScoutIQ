"""User interface module for the ScoutIQ application, built using customtkinter."""

import contextlib
import io
import json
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

from app.compare import Compare
from app.data_handler import VALID_POSITIONS, DataHandler
from app.exceptions import (
    DatasetFormatError,
    DatasetNotFoundError,
    DatasetReadError,
    IncompleteSquadError,
    PlayerNotFoundError,
    ScoutIQError,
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
    AVATAR_FALLBACK_BG_COLOR,
    AVATAR_SIZE,
    BAD_STAR_COLOUR_TRESHOLD,
    COMPARE_DRAW_COLOR,
    COMPARE_P1_COLOR,
    COMPARE_P2_COLOR,
    CONTROL_ICON_SIZE,
    CRITERIA_DEFAULT_MIN_VALUE,
    CRITERIA_SLIDER_MAX,
    CRITERIA_SLIDER_MIN,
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
    PROFILE_AGE_VALUE_COLOR,
    PROFILE_ATTR_DEFAULT_COLOR,
    PROFILE_AVATAR_SIZE,
    PROFILE_EDIT_BTN_COLOR,
    PROFILE_EDIT_BTN_HOVER,
    PROFILE_KEY_LABEL_COLOR,
    PROFILE_MV_LABEL_COLOR,
    PROFILE_MV_VALUE_COLOR,
    RIGHT_PANEL_BG_COLOR,
    ROW_AVATAR_RING_RADIUS,
    ROW_BG_EVEN,
    ROW_BG_ODD,
    ROW_BORDER_COLOR,
    ROW_CORNER_RADIUS,
    ROW_HOVER_EVEN,
    ROW_HOVER_LOW,
    ROW_HOVER_ODD,
    ROW_PAD_X,
    ROW_PAD_Y,
    ROW_POSITION_BADGE_HEIGHT,
    ROW_POSITION_BADGE_RADIUS,
    ROW_POSITION_BADGE_WIDTH,
    SEARCH_CHIP_BG_COLOR,
    SEARCH_CHIP_TEXT_COLOR,
    SEARCH_CRITERIA_GROUPS,
    SEARCH_PAGE_SIZE,
    SEARCH_RESULTS_CACHE_SIZE,
    SORT_ICON_PATH,
    STAR_IMAGE_SIZE,
    STATUS_ERROR_COLOR,
    SUMMARY_BAR_BG_COLOR,
    SWAP_ICON_PATH,
    TOOLTIP_BG_COLOR,
    TOOLTIP_TEXT_COLOR,
    USER_ICON_PATH,
    WATCHLIST_PATH,
    WATCHLIST_STAR_ACTIVE_COLOR,
    WATCHLIST_STAR_INACTIVE_COLOR,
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
    make_avatar_placeholder,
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
        self.avatar_fallback_large: ctk.CTkImage | None = None
        self.loading_icon: ctk.CTkImage | None = None
        self.dice_icon: ctk.CTkImage | None = None
        self.app_icon: ImageTk.PhotoImage | None = None

        self.player_image_cache: dict[str, ctk.CTkImage] = {}
        self.player_image_tasks: set[str] = set()
        self.avatar_image_refs: dict[ctk.CTkLabel, ctk.CTkImage] = {}
        self.list_rows: list[tk.Widget] = []
        self.sort_by_rating: bool = False

        self.search_criteria: dict[str, Any] = {}
        self._search_query: str = ""
        self._last_search_results: list[dict] = []
        self._search_total_results: list[dict] = []
        self._search_page: int = 1
        self._search_results_cache: dict[tuple, list[dict]] = {}
        self.search_view_frame: ctk.CTkFrame | None = None
        self._profile_origin: str = "tactical"
        self._search_origin: str = "search"
        self._profile_watch_btn: ctk.CTkButton | None = None
        self._watchlist: set[int] = set()
        self._load_watchlist()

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
            _icon_pil = Image.open(USER_ICON_PATH).convert("RGBA")
            self.user_icon = make_avatar_placeholder(AVATAR_SIZE, AVATAR_FALLBACK_BG_COLOR, _icon_pil)
            self.avatar_fallback_large = make_avatar_placeholder(
                PROFILE_AVATAR_SIZE, AVATAR_FALLBACK_BG_COLOR, _icon_pil
            )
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
                            size=PROFILE_AVATAR_SIZE,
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
            text="Save Squad with Tactic",
            fg_color=OPERATION_BUTTON_COLOR,
            text_color="white",
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            command=self._save_tactic_file,
        )
        self.btn_save.pack(side="right", padx=6, pady=6)
        _Tooltip(self.btn_save, "Save current squad to a JSON file")

        self.btn_load: ctk.CTkButton = ctk.CTkButton(
            file_group,
            text="Load Squad with Tactic",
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
        self.btn_compare_team = ctk.CTkButton(
            tactic_group,
            text="Compare Team",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_team_compare_dialog,
        )
        self.btn_compare_team.pack(side="right", padx=4)
        _Tooltip(self.btn_compare_team, "Compare your squad against an opponent team")
        self.btn_change: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Change Tactic",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_tactic_dialog,
        )
        self.btn_change.pack(side="right", padx=4)
        _Tooltip(self.btn_change, "Select a formation preset")

        self.btn_watchlist: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Watchlist",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_watchlist_frame,
        )
        self.btn_watchlist.pack(side="right", padx=4)
        _Tooltip(self.btn_watchlist, "View your player watchlist")

        self.btn_search: ctk.CTkButton = ctk.CTkButton(
            tactic_group,
            text="Search Player",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            command=self._open_search_frame,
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

    def _open_team_compare_dialog(self) -> None:  # noqa: PLR0915
        """Open dialog to compare the current user squad against a JSON opponent team."""
        squad_state = self.squad_selector.get_squad_state()
        if not squad_state or any(slot["assigned_player"] is None for slot in squad_state):
            show_status(self.status_label, self.after, "Squad must be complete to compare.", is_error=True)
            return

        dialog = ctk.CTkToplevel(self)
        dialog.title("Compare Squads")
        dialog.geometry("500x700")
        prepare_dialog(dialog, self)

        temp_compare = Compare(None, None, squad_state, None)
        available_teams = list(temp_compare._load_teams().keys())  # noqa: SLF001

        if not available_teams:
            ctk.CTkLabel(dialog, text="No opponent teams available.", text_color=STATUS_ERROR_COLOR).pack(pady=20)
            return

        top_frame = ctk.CTkFrame(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        top_frame.pack(fill="x", padx=16, pady=16)

        header_inner = ctk.CTkFrame(top_frame, fg_color="transparent")
        header_inner.pack(pady=12)

        ctk.CTkLabel(
            header_inner, text="Your Squad", font=(FONT_FAMILY, FONT_SIZE_H2, "bold"), text_color=OPERATION_BUTTON_COLOR
        ).pack(side="left", padx=10)

        ctk.CTkLabel(
            header_inner, text="VS", font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"), text_color=MARKET_VALUE_COLOR
        ).pack(side="left", padx=10)

        selected_team = ctk.StringVar(value=available_teams[0])
        team_dropdown = ctk.CTkOptionMenu(
            header_inner,
            values=available_teams,
            variable=selected_team,
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            button_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
        )
        team_dropdown.pack(side="left", padx=10)

        summary_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        summary_frame.pack(fill="x", padx=16, pady=(0, 10))

        results_frame = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        results_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        def run_comparison(*args: tuple) -> None:  # noqa: ARG001
            for widget in results_frame.winfo_children():
                widget.destroy()
            for widget in summary_frame.winfo_children():
                widget.destroy()

            opponent = selected_team.get()
            compare_engine = Compare(None, None, squad_state, {opponent: []}, team1_name="Your Squad")

            try:
                report = compare_engine.compare_teams()
            except (IncompleteSquadError, PlayerNotFoundError) as exc:
                ctk.CTkLabel(results_frame, text=str(exc), text_color=STATUS_ERROR_COLOR).pack(pady=10)
                return

            your_wins = sum(1 for w in report.values() if w == "Your Squad")
            opp_wins = sum(1 for w in report.values() if w not in ("Your Squad", "draw"))
            draws = sum(1 for w in report.values() if w == "draw")

            score_text = f"{your_wins}  -  {draws}  -  {opp_wins}"
            ctk.CTkLabel(
                summary_frame,
                text="W - D - L",
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                text_color=MARKET_VALUE_COLOR,
            ).pack(pady=2)
            ctk.CTkLabel(summary_frame, text=score_text, font=(FONT_FAMILY, 24, "bold"), text_color="#e8edf3").pack(
                pady=(0, 10)
            )

            col_hdr = ctk.CTkFrame(results_frame, fg_color="transparent")
            col_hdr.pack(fill="x", padx=4, pady=(0, 4))
            ctk.CTkLabel(
                col_hdr,
                text="You",
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                text_color=MARKET_VALUE_COLOR,
                width=50,
            ).pack(side="left", padx=10)
            ctk.CTkLabel(
                col_hdr, text="Attribute", font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"), text_color=MARKET_VALUE_COLOR
            ).pack(side="left", expand=True)
            ctk.CTkLabel(
                col_hdr,
                text="Opp",
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                text_color=MARKET_VALUE_COLOR,
                width=50,
            ).pack(side="right", padx=10)

            for i, (attr, winner) in enumerate(report.items()):
                row_bg = ROW_BG_EVEN if i % 2 == 0 else ROW_BG_ODD
                row = ctk.CTkFrame(results_frame, fg_color=row_bg, corner_radius=6)
                row.pack(fill="x", pady=2, padx=4)

                you_won = winner == "Your Squad"
                opp_won = winner not in ("Your Squad", "draw")
                draw = winner == "draw"

                left_color = OPERATION_BUTTON_COLOR if you_won else MARKET_VALUE_COLOR
                left_indicator = "✓" if you_won else "=" if draw else ""
                ctk.CTkLabel(
                    row,
                    text=left_indicator,
                    text_color=left_color,
                    font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                    width=50,
                ).pack(side="left", padx=10, pady=6)

                ctk.CTkLabel(
                    row,
                    text=attr.title(),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    text_color=PROFILE_ATTR_DEFAULT_COLOR,
                ).pack(side="left", expand=True)

                right_color = STATUS_ERROR_COLOR if opp_won else MARKET_VALUE_COLOR
                right_indicator = "✓" if opp_won else "=" if draw else ""
                ctk.CTkLabel(
                    row,
                    text=right_indicator,
                    text_color=right_color,
                    font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                    width=50,
                ).pack(side="right", padx=10, pady=6)

        selected_team.trace_add("write", run_comparison)  # type: ignore[ty:invalid-argument-type]
        run_comparison()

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
        _Tooltip(self.btn_random, "Randomly fill slots")

        self.btn_best_xi: ctk.CTkButton = ctk.CTkButton(
            self.right_header,
            text="★",
            width=30,
            fg_color="transparent",
            text_color=OPERATION_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            font=(FONT_FAMILY, 16, "bold"),
            command=self._handle_pick_best,
        )
        self.btn_best_xi.pack(side="right", padx=(4, 0))
        _Tooltip(self.btn_best_xi, "Pick best random available players for each slot")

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
            rating_color = "#e8edf3"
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

    def _open_search_frame(self) -> None:
        """Replace the main tactical view with the in-place player search panel."""
        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()
            self.full_profile_frame = None
        if hasattr(self, "search_view_frame") and self.search_view_frame:
            self.search_view_frame.destroy()
            self.search_view_frame = None

        try:
            self.left_div.grid_forget()
            self.right_div.grid_forget()
        except tk.TclError:
            pass

        self.search_view_frame = ctk.CTkFrame(
            self.main_container,
            fg_color=RIGHT_PANEL_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        self.search_view_frame.grid(row=0, column=0, columnspan=2, sticky="nsew")
        self.search_view_frame.grid_rowconfigure(3, weight=1)
        self.search_view_frame.grid_columnconfigure(0, weight=1)

        search_bar_row = ctk.CTkFrame(self.search_view_frame, fg_color="transparent")
        search_bar_row.grid(row=0, column=0, sticky="ew", padx=16, pady=14)
        search_bar_row.grid_columnconfigure(0, weight=1)

        self.search_name_entry = ctk.CTkEntry(
            search_bar_row,
            placeholder_text="Search by player name...",
            height=36,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            border_color=ROW_BORDER_COLOR,
            fg_color=FILE_GROUP_BG_COLOR,
        )
        self.search_name_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        if self._search_query:
            self.search_name_entry.insert(0, self._search_query)

        active_count = len(self.search_criteria)
        criteria_label = "\u2699\u2002Criteria" + (f" ({active_count})" if active_count else "")
        self.criteria_btn = ctk.CTkButton(
            search_bar_row,
            text=criteria_label,
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            height=36,
            width=140,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._open_criteria_dialog,
        )
        self.criteria_btn.grid(row=0, column=1, padx=(0, 8))

        ctk.CTkButton(
            search_bar_row,
            text="Search",
            fg_color=OPERATION_BUTTON_COLOR,
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            height=36,
            width=90,
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._run_player_search,
        ).grid(row=0, column=2)

        self.criteria_chips_outer = ctk.CTkFrame(self.search_view_frame, fg_color="transparent")
        self.criteria_chips_outer.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 4))
        self._update_criteria_chips()

        ctk.CTkFrame(self.search_view_frame, height=1, fg_color=WINDOW_CHANGE_BUTTON_COLOR).grid(
            row=2, column=0, sticky="ew"
        )

        self.search_results_scroll = ctk.CTkScrollableFrame(
            self.search_view_frame,
            fg_color="transparent",
        )
        self.search_results_scroll.grid(row=3, column=0, sticky="nsew", padx=5, pady=(8, 0))

        self.search_pagination_bar = ctk.CTkFrame(self.search_view_frame, fg_color="transparent", height=44)
        self.search_pagination_bar.grid(row=4, column=0, sticky="ew", padx=16, pady=(4, 10))
        self.search_pagination_bar.grid_columnconfigure(1, weight=1)

        self._search_origin = "search"
        if not self._search_total_results:
            self._search_total_results = self.data_handler.players
            self._search_page = 1
        self._render_search_page()

        self.search_name_entry.bind("<Return>", lambda _e: self._run_player_search())
        self.after(50, self.search_name_entry.focus_set)

    def _run_player_search(self) -> None:
        """Execute player search with cache; reset to page 1 on new queries."""
        query = ""
        if hasattr(self, "search_name_entry") and self.search_name_entry.winfo_exists():
            query = self.search_name_entry.get().strip()
        self._search_query = query

        cache_key: tuple = (
            query.lower(),
            frozenset((k, str(v)) for k, v in self.search_criteria.items()),
        )
        if cache_key in self._search_results_cache:
            results = self._search_results_cache[cache_key]
        else:
            base: list[dict] = self.data_handler.search_players_by_name(query) if query else self.data_handler.players

            stat_criteria = {k: v for k, v in self.search_criteria.items() if k != "POSITION"}
            position_filter: str | None = self.search_criteria.get("POSITION")  # type: ignore[assignment]

            results = [
                p
                for p in base
                if all(p.get(k) is not None and p.get(k) >= v for k, v in stat_criteria.items())  # type: ignore[operator]
                and (not position_filter or p.get("POSITION") == position_filter)
            ]

            if len(self._search_results_cache) >= SEARCH_RESULTS_CACHE_SIZE:
                self._search_results_cache.pop(next(iter(self._search_results_cache)))
            self._search_results_cache[cache_key] = results

        self._last_search_results = results
        self._search_total_results = results
        self._search_page = 1
        self._render_search_page()

    def _render_search_page(self) -> None:
        """Render the current page of search results and rebuild the pagination bar."""
        if not hasattr(self, "search_results_scroll") or not self.search_results_scroll.winfo_exists():
            return

        for w in self.search_results_scroll.winfo_children():
            w.destroy()

        total = len(self._search_total_results)
        total_pages = max(1, (total + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE)
        self._search_page = max(1, min(self._search_page, total_pages))

        if total == 0:
            ctk.CTkLabel(
                self.search_results_scroll,
                text="No players found matching your criteria.",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color=MARKET_VALUE_COLOR,
            ).pack(expand=True, pady=40)
        else:
            page_players = self.data_handler.paginate_players(
                self._search_total_results, self._search_page, SEARCH_PAGE_SIZE
            )
            for idx, player in enumerate(page_players):
                self._create_search_player_row(player, idx)

        if not hasattr(self, "search_pagination_bar") or not self.search_pagination_bar.winfo_exists():
            return
        for w in self.search_pagination_bar.winfo_children():
            w.destroy()

        if total == 0:
            return

        prev_state = "normal" if self._search_page > 1 else "disabled"
        next_state = "normal" if self._search_page < total_pages else "disabled"
        dim = WINDOW_CHANGE_BUTTON_COLOR
        dim_inactive = FILE_GROUP_BG_COLOR

        ctk.CTkButton(
            self.search_pagination_bar,
            text="\u2190  Prev",
            width=80,
            height=30,
            fg_color=dim if self._search_page > 1 else dim_inactive,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            state=prev_state,
            command=self._search_prev_page,
        ).grid(row=0, column=0)

        ctk.CTkLabel(
            self.search_pagination_bar,
            text=f"Page {self._search_page} / {total_pages}  \u00b7  {total:,} result{'s' if total != 1 else ''}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color=MARKET_VALUE_COLOR,
            anchor="center",
        ).grid(row=0, column=1, sticky="ew", padx=12)

        ctk.CTkButton(
            self.search_pagination_bar,
            text="Next  \u2192",
            width=80,
            height=30,
            fg_color=dim if self._search_page < total_pages else dim_inactive,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            state=next_state,
            command=self._search_next_page,
        ).grid(row=0, column=2)

    def _search_prev_page(self) -> None:
        """Navigate to the previous results page."""
        if self._search_page > 1:
            self._search_page -= 1
            self._render_search_page()

    def _search_next_page(self) -> None:
        """Navigate to the next results page."""
        total_pages = max(1, (len(self._search_total_results) + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE)
        if self._search_page < total_pages:
            self._search_page += 1
            self._render_search_page()

    def _create_search_player_row(self, player_data: dict, row_index: int) -> None:  # noqa: PLR0915, C901
        """Build one clickable row for the search results list."""
        position = str(player_data.get("POSITION", "?"))
        full_name = f"{player_data.get('NAME', '')} {player_data.get('SURNAME', '')}".strip()
        age = str(player_data.get("AGE", "?"))
        raw_mv = int(player_data.get("MARKET VALUE", 0) or 0)
        market_value = self.squad_rating.format_market_value(raw_mv)
        pos_color = get_color_for_position(position)

        row_bg = ROW_BG_EVEN if row_index % 2 == 0 else ROW_BG_ODD
        row_hover = ROW_HOVER_EVEN if row_index % 2 == 0 else ROW_HOVER_ODD

        row = ctk.CTkFrame(
            self.search_results_scroll,
            fg_color=row_bg,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
            corner_radius=ROW_CORNER_RADIUS,
            cursor=CURSOR_HAND,
        )
        row.pack(fill="x", pady=3, padx=ROW_PAD_X)

        compare_lbl = ctk.CTkLabel(
            row,
            text="⇋",
            font=(FONT_FAMILY, 18, "bold"),
            text_color=PROFILE_MV_LABEL_COLOR,
            cursor=CURSOR_HAND,
            width=24,
        )
        compare_lbl.pack(side="right", padx=(0, 10))
        _Tooltip(compare_lbl, "Compare with another player")

        def initiate_compare(_e: tk.Event) -> str:
            self._open_player_compare_search(player_data)
            return "break"

        compare_lbl.bind("<Button-1>", initiate_compare)

        def _on_enter(_e: tk.Event) -> None:
            if row.winfo_exists():
                row.configure(fg_color=row_hover)

        def _on_leave(_e: tk.Event) -> None:
            if row.winfo_exists():
                row.configure(fg_color=row_bg)

        ctk.CTkLabel(
            row,
            text=position,
            fg_color=pos_color,
            width=ROW_POSITION_BADGE_WIDTH,
            height=ROW_POSITION_BADGE_HEIGHT,
            corner_radius=ROW_POSITION_BADGE_RADIUS,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color="#ffffff",
        ).pack(side="left", padx=(10, 10), pady=ROW_PAD_Y)

        name_label = ctk.CTkLabel(
            row,
            text=full_name,
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color="#e8edf3",
            anchor="w",
        )
        name_label.pack(side="left", fill="x", expand=True)

        assign_lbl = ctk.CTkLabel(
            row,
            text="+ Squad",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=OPERATION_BUTTON_COLOR,
            fg_color=FILE_GROUP_BG_COLOR,
            corner_radius=4,
            cursor=CURSOR_HAND,
            padx=6,
            pady=2,
        )
        assign_lbl.pack(side="right", padx=(0, 8))

        def on_assign(_e: tk.Event) -> str:
            self._open_slot_picker(player_data, position)
            return "break"

        assign_lbl.bind("<Button-1>", on_assign)

        right_frame = ctk.CTkFrame(row, fg_color="transparent")
        right_frame.pack(side="right", padx=(0, 16))

        mv_label = ctk.CTkLabel(
            right_frame,
            text=f"\u20ac{market_value}",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color=PROFILE_MV_VALUE_COLOR,
            width=80,
            anchor="e",
        )
        mv_label.pack(side="right", padx=(12, 0))

        age_label = ctk.CTkLabel(
            right_frame,
            text=f"{age} yr",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color=PROFILE_AGE_VALUE_COLOR,
            width=46,
            anchor="e",
        )
        age_label.pack(side="right")

        player_id = int(player_data.get("ID", 0))
        is_watching = self._is_in_watchlist(player_id)
        watch_lbl = ctk.CTkLabel(
            row,
            text="★" if is_watching else "☆",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            text_color=WATCHLIST_STAR_ACTIVE_COLOR if is_watching else WATCHLIST_STAR_INACTIVE_COLOR,
            cursor=CURSOR_HAND,
            width=24,
        )
        watch_lbl.pack(side="right", padx=(0, 4))

        def toggle_watch(_e: tk.Event) -> str:
            pid = int(player_data.get("ID", 0))
            is_now = self._toggle_watchlist(pid)
            watch_lbl.configure(
                text="★" if is_now else "☆",
                text_color=WATCHLIST_STAR_ACTIVE_COLOR if is_now else WATCHLIST_STAR_INACTIVE_COLOR,
            )
            if self._search_origin == "watchlist" and not is_now:
                self._search_total_results = [p for p in self._search_total_results if int(p.get("ID", -1)) != pid]
                self._render_search_page()
            return "break"

        watch_lbl.bind("<Button-1>", toggle_watch)

        def open_profile(_e: tk.Event) -> None:
            evaluated = self.squad_rating.evaluate_player_for_slot(player_data, position)
            self._show_player_profile(player_data, evaluated, origin=self._search_origin)

        for widget in [row, name_label, age_label, mv_label]:
            widget.bind("<Button-1>", open_profile)
            widget.bind("<Enter>", _on_enter)
            widget.bind("<Leave>", _on_leave)

    def _open_player_compare_search(self, player1_data: dict) -> None:
        """Open a search dialog to select a second player for comparison."""
        p1_name = f"{player1_data.get('NAME', '')} {player1_data.get('SURNAME', '')}".strip()

        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Compare: {p1_name} vs ...")
        dialog.geometry("400x500")
        prepare_dialog(dialog, self)

        search_var = ctk.StringVar()
        search_entry = ctk.CTkEntry(dialog, textvariable=search_var, placeholder_text="Search second player by name...")
        search_entry.pack(fill="x", padx=16, pady=16)

        results_frame = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        results_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        def execute_search(*args: tuple) -> None:  # noqa: ARG001
            for widget in results_frame.winfo_children():
                widget.destroy()

            query = search_var.get().strip()
            if not query:
                return

            results = self.data_handler.search_players_by_name_to_correct_position(
                query, player1_data.get("POSITION", "")
            )

            p1_id = player1_data.get("ID")
            results = [p for p in results if p.get("ID") != p1_id][:20]

            if not results:
                ctk.CTkLabel(results_frame, text="No matches found.", text_color=MARKET_VALUE_COLOR).pack(pady=10)
                return

            for p2 in results:
                name = f"{p2.get('NAME', '')} {p2.get('SURNAME', '')}".strip()

                btn = ctk.CTkButton(
                    results_frame,
                    text=name,
                    anchor="w",
                    fg_color=FILE_GROUP_BG_COLOR,
                    hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
                    command=lambda p2_data=p2: [dialog.destroy(), self._show_player_comparison(player1_data, p2_data)],
                )
                btn.pack(fill="x", pady=2)

        search_var.trace_add("write", execute_search)  # type: ignore[ty:invalid-argument-type]
        search_entry.focus_set()

    def _show_player_comparison(self, player1: dict, player2: dict) -> None:  # noqa: PLR0915
        """Render the side-by-side player comparison interface with structured alignment and formatting."""
        p1_name = f"{player1.get('NAME', '')} {player1.get('SURNAME', '')}".strip()
        p2_name = f"{player2.get('NAME', '')} {player2.get('SURNAME', '')}".strip()

        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Comparison: {p1_name} vs {p2_name}")
        dialog.geometry("650x800")
        prepare_dialog(dialog, self)

        compare_engine = Compare(player1, player2, None, None)
        report = compare_engine.compare_players(None, None)

        p1_wins = sum(1 for w in report.values() if w == p1_name)
        p2_wins = sum(1 for w in report.values() if w == p2_name)
        draws = sum(1 for w in report.values() if w == "draw")

        header = ctk.CTkFrame(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        header.pack(fill="x", padx=16, pady=16)

        p1_profile = ctk.CTkFrame(header, fg_color="transparent")
        p1_profile.pack(side="left", expand=True, fill="both", padx=10, pady=12)

        p1_img_lbl = ctk.CTkLabel(p1_profile, text="", image=self.avatar_fallback_large)
        p1_img_lbl.pack(pady=(0, 6))
        ctk.CTkLabel(
            p1_profile, text=p1_name, font=(FONT_FAMILY, 16, "bold"), text_color=COMPARE_P1_COLOR, wraplength=180
        ).pack()

        center_profile = ctk.CTkFrame(header, fg_color="transparent")
        center_profile.pack(side="left", padx=10, pady=12)

        ctk.CTkLabel(center_profile, text="VS", font=(FONT_FAMILY, 14, "bold"), text_color=MARKET_VALUE_COLOR).pack()
        ctk.CTkLabel(
            center_profile, text="W - D - W", font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"), text_color=MARKET_VALUE_COLOR
        ).pack(pady=(4, 2))

        score_text = f"{p1_wins}  -  {draws}  -  {p2_wins}"
        ctk.CTkLabel(center_profile, text=score_text, font=(FONT_FAMILY, 24, "bold"), text_color="#e8edf3").pack()

        p2_profile = ctk.CTkFrame(header, fg_color="transparent")
        p2_profile.pack(side="right", expand=True, fill="both", padx=10, pady=12)

        p2_img_lbl = ctk.CTkLabel(p2_profile, text="", image=self.avatar_fallback_large)
        p2_img_lbl.pack(pady=(0, 6))
        ctk.CTkLabel(
            p2_profile, text=p2_name, font=(FONT_FAMILY, 16, "bold"), text_color=COMPARE_P2_COLOR, wraplength=180
        ).pack()

        if player1.get("PLAYER IMAGE"):
            self._load_large_player_image_async(
                player1["PLAYER IMAGE"], lambda img: p1_img_lbl.configure(image=img) if img else None
            )
        if player2.get("PLAYER IMAGE"):
            self._load_large_player_image_async(
                player2["PLAYER IMAGE"], lambda img: p2_img_lbl.configure(image=img) if img else None
            )

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        col_hdr = ctk.CTkFrame(scroll, fg_color="transparent")
        col_hdr.pack(fill="x", padx=4, pady=(0, 6))

        ctk.CTkLabel(
            col_hdr, text="Rating", font=(FONT_FAMILY, 12, "bold"), text_color=MARKET_VALUE_COLOR, width=120, anchor="e"
        ).pack(side="left", padx=20)
        ctk.CTkLabel(
            col_hdr, text="Rating", font=(FONT_FAMILY, 12, "bold"), text_color=MARKET_VALUE_COLOR, width=120, anchor="w"
        ).pack(side="right", padx=20)
        ctk.CTkLabel(
            col_hdr, text="Attribute", font=(FONT_FAMILY, 12, "bold"), text_color=MARKET_VALUE_COLOR, anchor="center"
        ).pack(fill="x", expand=True)

        for i, (attr, winner) in enumerate(report.items()):
            row_bg = ROW_BG_EVEN if i % 2 == 0 else ROW_BG_ODD
            row = ctk.CTkFrame(scroll, fg_color=row_bg, corner_radius=6)
            row.pack(fill="x", pady=3, padx=4)

            if attr == "MARKET VALUE":
                try:
                    v1_raw = int(player1.get(attr, 0) or 0)
                    v2_raw = int(player2.get(attr, 0) or 0)
                    val1 = f"€{self.squad_rating.format_market_value(v1_raw)}" if v1_raw else "-"
                    val2 = f"€{self.squad_rating.format_market_value(v2_raw)}" if v2_raw else "-"
                except ValueError, TypeError:
                    val1 = str(player1.get(attr, "-"))
                    val2 = str(player2.get(attr, "-"))
            else:
                val1 = str(player1.get(attr, "-"))
                val2 = str(player2.get(attr, "-"))

            p1_won = winner == p1_name
            p2_won = winner == p2_name
            draw = winner == "draw"

            p1_color = COMPARE_P1_COLOR if p1_won else COMPARE_DRAW_COLOR if draw else PROFILE_ATTR_DEFAULT_COLOR
            p2_color = COMPARE_P2_COLOR if p2_won else COMPARE_DRAW_COLOR if draw else PROFILE_ATTR_DEFAULT_COLOR

            ctk.CTkLabel(
                row, text=val1, font=(FONT_FAMILY, 16, "bold"), text_color=p1_color, width=120, anchor="e"
            ).pack(side="left", padx=20, pady=8)

            ctk.CTkLabel(
                row, text=val2, font=(FONT_FAMILY, 16, "bold"), text_color=p2_color, width=120, anchor="w"
            ).pack(side="right", padx=20, pady=8)

            ctk.CTkLabel(
                row,
                text=attr.title(),
                font=(FONT_FAMILY, 14, "bold"),
                text_color=PROFILE_KEY_LABEL_COLOR,
                anchor="center",
            ).pack(fill="x", expand=True, pady=8)

    def _update_criteria_chips(self) -> None:
        """Refresh the active criteria chips row beneath the search bar."""
        if not hasattr(self, "criteria_chips_outer") or not self.criteria_chips_outer.winfo_exists():
            return
        for w in self.criteria_chips_outer.winfo_children():
            w.destroy()
        if not self.search_criteria:
            return

        for attr, value in self.search_criteria.items():
            chip = ctk.CTkFrame(
                self.criteria_chips_outer,
                fg_color=SEARCH_CHIP_BG_COLOR,
                corner_radius=12,
            )
            chip.pack(side="left", padx=(0, 5), pady=2)

            chip_text = f"Pos: {value}" if attr == "POSITION" else f"{attr.title()} \u2265{value}"
            ctk.CTkLabel(
                chip,
                text=chip_text,
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                text_color=SEARCH_CHIP_TEXT_COLOR,
            ).pack(side="left", padx=(8, 2), pady=3)

            close_lbl = ctk.CTkLabel(
                chip,
                text=" \u2715",
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                text_color=SEARCH_CHIP_TEXT_COLOR,
                cursor=CURSOR_HAND,
            )
            close_lbl.pack(side="left", padx=(0, 6), pady=3)
            close_lbl.bind("<Button-1>", lambda _e, a=attr: self._remove_criteria_chip(a))

    def _remove_criteria_chip(self, attr: str) -> None:
        """Remove a single criteria chip and refresh the chips and button label."""
        self.search_criteria.pop(attr, None)
        self._update_criteria_chips()
        self._update_criteria_button()

    def _update_criteria_button(self) -> None:
        """Sync the Criteria button label with the current count of active criteria."""
        if not hasattr(self, "criteria_btn") or not self.criteria_btn.winfo_exists():
            return
        count = len(self.search_criteria)
        text = "\u2699\u2002Criteria" + (f" ({count})" if count else "")
        self.criteria_btn.configure(text=text)

    def _load_watchlist(self) -> None:
        """Load watchlist player IDs from disk."""
        try:
            with Path(WATCHLIST_PATH).open(encoding="utf-8") as f:  # type: ignore[attr-defined]
                data = json.load(f)
            if isinstance(data, list):
                self._watchlist = {int(x) for x in data if str(x).isdigit()}
        except OSError, json.JSONDecodeError, ValueError:
            self._watchlist = set()

    def _save_watchlist(self) -> None:
        """Persist current watchlist to disk."""
        try:
            with Path(WATCHLIST_PATH).open(mode="w", encoding="utf-8") as f:  # type: ignore[attr-defined]
                json.dump(sorted(self._watchlist), f, indent=2)
        except OSError:
            show_status(self.status_label, self.after, "Failed to save watchlist.", is_error=True)

    def _is_in_watchlist(self, player_id: int) -> bool:
        return int(player_id) in self._watchlist

    def _toggle_watchlist(self, player_id: int) -> bool:
        """Toggle player in/out of watchlist. Returns True if now in watchlist."""
        pid = int(player_id)
        if pid in self._watchlist:
            self._watchlist.discard(pid)
            self._save_watchlist()
            return False
        self._watchlist.add(pid)
        self._save_watchlist()
        return True

    def _toggle_watchlist_profile(self, player_id: int) -> None:
        """Toggle watchlist from the profile top bar and update the button."""
        is_now = self._toggle_watchlist(player_id)
        if hasattr(self, "_profile_watch_btn") and self._profile_watch_btn and self._profile_watch_btn.winfo_exists():
            self._profile_watch_btn.configure(
                text="\u2605  Watching" if is_now else "\u2606  Watchlist",
                fg_color=WATCHLIST_STAR_ACTIVE_COLOR if is_now else WINDOW_CHANGE_BUTTON_COLOR,
                text_color="#1a1a1a" if is_now else PROFILE_ATTR_DEFAULT_COLOR,
                hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            )
        show_status(self.status_label, self.after, "Added to watchlist" if is_now else "Removed from watchlist")

    def _open_player_edit_dialog(self, player_data: dict, origin: str) -> None:  # noqa: PLR0915
        """Open FM-style attribute editor. Validates, saves to CSV, refreshes profile."""
        player_id = int(player_data.get("ID", 0))
        full_name = f"{player_data.get('NAME', '')} {player_data.get('SURNAME', '')}".strip()
        position = str(player_data.get("POSITION", ""))

        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Edit \u2014 {full_name}")
        dialog.geometry("680x600")
        prepare_dialog(dialog, self)

        edit_groups: dict[str, list[str]] = {
            "Technical": [
                "FINISHING",
                "DRIBBLING",
                "FIRST TOUCH",
                "HEADING",
                "MARKING",
                "CORNERS",
                "CROSSING",
                "PASSING",
                "PENALTY TAKING",
                "FREE KICK TAKING",
                "TECHNIQUE",
                "TACKLING",
                "LONG SHOTS",
                "LONG THROWS",
            ],
            "Mental": [
                "AGGRESSION",
                "BRAVERY",
                "WORK RATE",
                "DECISIONS",
                "DETERMINATION",
                "CONCENTRATION",
                "LEADERSHIP",
                "ANTICIPATION",
                "FLAIR",
                "POSITIONING",
                "COMPOSURE",
                "TEAMWORK",
                "OFF THE BALL",
                "VISION",
            ],
            "Physical": [
                "AGILITY",
                "STAMINA",
                "BALANCE",
                "STRENGTH",
                "PACE",
                "ACCELERATION",
                "NATURAL FITNESS",
                "JUMPING REACH",
            ],
            "Goalkeeping": ["GOALKEEPING ABILITY"],
        }

        name_hdr = ctk.CTkFrame(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        name_hdr.pack(fill="x", padx=12, pady=(12, 6))

        ctk.CTkLabel(
            name_hdr,
            text=full_name,
            font=(FONT_FAMILY, FONT_SIZE_H2, "bold"),
            text_color=PROFILE_ATTR_DEFAULT_COLOR,
        ).pack(side="left", padx=16, pady=10)

        pos_color = get_color_for_position(position)
        ctk.CTkLabel(
            name_hdr,
            text=f"  {position}  ",
            fg_color=pos_color,
            text_color="#ffffff",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=4,
        ).pack(side="left", padx=(0, 16), pady=10)

        gen_frame = ctk.CTkFrame(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        gen_frame.pack(fill="x", padx=12, pady=(0, 6))

        ctk.CTkLabel(
            gen_frame,
            text="GENERAL",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=OPERATION_BUTTON_COLOR,
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(8, 4))

        age_var = tk.StringVar(value=str(player_data.get("AGE", "")))
        ctk.CTkLabel(
            gen_frame, text="Age", font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"), text_color=MARKET_VALUE_COLOR
        ).grid(row=1, column=0, padx=(16, 6), pady=(0, 10))
        ctk.CTkEntry(gen_frame, textvariable=age_var, width=70, height=30, font=(FONT_FAMILY, FONT_SIZE_BODY)).grid(
            row=1, column=1, padx=(0, 24), pady=(0, 10)
        )

        raw_mv = int(player_data.get("MARKET VALUE", 0) or 0)
        mv_var = tk.StringVar(value=f"{raw_mv / 1_000_000:.2f}")
        ctk.CTkLabel(
            gen_frame,
            text="Market Value (\u20acM)",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=MARKET_VALUE_COLOR,
        ).grid(row=1, column=2, padx=(0, 6), pady=(0, 10))
        ctk.CTkEntry(gen_frame, textvariable=mv_var, width=100, height=30, font=(FONT_FAMILY, FONT_SIZE_BODY)).grid(
            row=1, column=3, padx=(0, 16), pady=(0, 10)
        )

        tabs = ctk.CTkTabview(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        tabs.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        edit_vars: dict[str, tk.IntVar] = {}

        for group_name, attrs in edit_groups.items():
            tab_frame = tabs.add(group_name)
            scroll = ctk.CTkScrollableFrame(tab_frame, fg_color="transparent")
            scroll.pack(fill="both", expand=True)
            scroll.grid_columnconfigure(1, weight=1)

            for row_idx, attr in enumerate(attrs):
                current = int(player_data.get(attr, 10) or 10)
                var = tk.IntVar(value=current)
                edit_vars[attr] = var

                ctk.CTkLabel(
                    scroll,
                    text=attr.title(),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    text_color=PROFILE_ATTR_DEFAULT_COLOR,
                    width=160,
                    anchor="w",
                ).grid(row=row_idx, column=0, sticky="w", padx=(12, 4), pady=3)

                val_lbl = ctk.CTkLabel(
                    scroll,
                    text=str(current),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    text_color=get_profile_attribute_color(str(current)),
                    width=28,
                    anchor="e",
                )

                def _on_slide(v: float, lbl: ctk.CTkLabel = val_lbl, ivar: tk.IntVar = var) -> None:
                    iv = round(v)
                    ivar.set(iv)
                    lbl.configure(text=str(iv), text_color=get_profile_attribute_color(str(iv)))

                ctk.CTkSlider(
                    scroll,
                    from_=1,
                    to=20,
                    variable=var,
                    width=200,
                    command=_on_slide,
                    button_color=OPERATION_BUTTON_COLOR,
                    button_hover_color=OPERATION_BUTTON_HOVER_COLOR,
                    progress_color=OPERATION_BUTTON_COLOR,
                ).grid(row=row_idx, column=1, sticky="ew", padx=4, pady=3)
                val_lbl.grid(row=row_idx, column=2, sticky="e", padx=(2, 12), pady=3)

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 12))

        def save_changes() -> None:
            updates: dict = {}
            age_str = age_var.get().strip()
            if not age_str.isdigit() or int(age_str) < 1:
                show_status(
                    self.status_label, self.after, "Invalid age \u2014 must be a positive integer.", is_error=True
                )
                return
            updates["AGE"] = int(age_str)
            try:
                mv_float = float(mv_var.get().strip().replace(",", "."))
            except ValueError:
                show_status(
                    self.status_label,
                    self.after,
                    "Invalid market value \u2014 enter a number in millions.",
                    is_error=True,
                )
                return
            if mv_float < 0:
                show_status(self.status_label, self.after, "Market value cannot be negative.", is_error=True)
                return
            updates["MARKET VALUE"] = int(mv_float * 1_000_000)
            for attr_key, ivar in edit_vars.items():
                updates[attr_key] = int(ivar.get())

            try:
                self.data_handler.update_player_info(player_id, updates)
                self.data_handler.save_dataset({})
            except ScoutIQError as exc:
                show_status(self.status_label, self.after, f"Save failed: {exc}", is_error=True)
                return

            self._search_results_cache.clear()
            self._refresh_ui()

            updated_data = self.data_handler.get_player_info(player_id)
            updated_eval = self.squad_rating.evaluate_player_for_slot(updated_data, position)
            show_status(self.status_label, self.after, f"Saved changes for {full_name}")
            dialog.destroy()
            self._show_player_profile(updated_data, updated_eval, origin=origin)

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            width=100,
            command=dialog.destroy,
        ).pack(side="left")

        ctk.CTkButton(
            btn_row,
            text="Save Changes",
            fg_color=OPERATION_BUTTON_COLOR,
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            width=120,
            command=save_changes,
        ).pack(side="right")

    def _clear_watchlist(self) -> None:
        """Remove all players from the watchlist and refresh the watchlist view."""
        self._watchlist.clear()
        self._save_watchlist()
        self._search_total_results = []
        self._search_page = 1
        self._render_search_page()
        show_status(self.status_label, self.after, "Watchlist cleared.")

    def _open_watchlist_frame(self) -> None:
        """Open the watchlist view, reusing the search frame infrastructure."""
        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()
            self.full_profile_frame = None
        if hasattr(self, "search_view_frame") and self.search_view_frame:
            self.search_view_frame.destroy()
            self.search_view_frame = None
        try:
            self.left_div.grid_forget()
            self.right_div.grid_forget()
        except tk.TclError:
            pass

        self._search_origin = "watchlist"

        self.search_view_frame = ctk.CTkFrame(
            self.main_container,
            fg_color=RIGHT_PANEL_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        self.search_view_frame.grid(row=0, column=0, columnspan=2, sticky="nsew")
        self.search_view_frame.grid_rowconfigure(3, weight=1)
        self.search_view_frame.grid_columnconfigure(0, weight=1)

        wl_header = ctk.CTkFrame(self.search_view_frame, fg_color="transparent")
        wl_header.grid(row=0, column=0, sticky="ew", padx=16, pady=14)
        wl_header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            wl_header,
            text="\u2605  Watchlist",
            font=(FONT_FAMILY, FONT_SIZE_H2, "bold"),
            text_color=WATCHLIST_STAR_ACTIVE_COLOR,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            wl_header,
            text="Clear All",
            width=90,
            height=32,
            fg_color=STATUS_ERROR_COLOR,
            hover_color="#c0392b",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            command=self._clear_watchlist,
        ).grid(row=0, column=2)

        ctk.CTkFrame(self.search_view_frame, height=1, fg_color=WINDOW_CHANGE_BUTTON_COLOR).grid(
            row=2, column=0, sticky="ew"
        )

        self.search_results_scroll = ctk.CTkScrollableFrame(self.search_view_frame, fg_color="transparent")
        self.search_results_scroll.grid(row=3, column=0, sticky="nsew", padx=5, pady=(8, 0))

        self.search_pagination_bar = ctk.CTkFrame(self.search_view_frame, fg_color="transparent", height=44)
        self.search_pagination_bar.grid(row=4, column=0, sticky="ew", padx=16, pady=(4, 10))
        self.search_pagination_bar.grid_columnconfigure(1, weight=1)

        wl_players = [p for p in self.data_handler.players if self._is_in_watchlist(int(p.get("ID", -1)))]
        self._search_total_results = wl_players
        self._search_page = 1
        self._render_search_page()

    def _open_criteria_dialog(self) -> None:  # noqa: PLR0915, C901
        """Open an FM24-style criteria selection dialog with attribute sliders."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Search Criteria")
        dialog.geometry("700x540")
        prepare_dialog(dialog, self)

        working_criteria: dict[str, Any] = dict(self.search_criteria)
        position_var = tk.StringVar(value=str(working_criteria.get("POSITION", "Any")))

        main = ctk.CTkFrame(dialog, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        main.grid_columnconfigure(0, weight=1, uniform="col")
        main.grid_columnconfigure(1, weight=1, uniform="col")
        main.grid_rowconfigure(0, weight=1)

        left_scroll = ctk.CTkScrollableFrame(
            main,
            label_text="  Attributes",
            label_font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            fg_color=FILE_GROUP_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        left_scroll.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        right_scroll = ctk.CTkScrollableFrame(
            main,
            label_text="  Selected Criteria",
            label_font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            fg_color=FILE_GROUP_BG_COLOR,
            corner_radius=8,
            border_width=1,
            border_color=ROW_BORDER_COLOR,
        )
        right_scroll.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        attr_buttons: dict[str, ctk.CTkButton] = {}

        def refresh_right() -> None:
            for w in right_scroll.winfo_children():
                w.destroy()
            stat_items = {k: v for k, v in working_criteria.items() if k != "POSITION"}
            if not stat_items:
                ctk.CTkLabel(
                    right_scroll,
                    text="No criteria selected.\nClick attributes on the left\nto add filters.",
                    font=(FONT_FAMILY, FONT_SIZE_SMALL),
                    text_color=MARKET_VALUE_COLOR,
                    justify="center",
                ).pack(expand=True, pady=30)
                return
            for attr, min_val in list(stat_items.items()):
                row_frame = ctk.CTkFrame(
                    right_scroll,
                    fg_color=FILE_GROUP_BG_COLOR,
                    border_width=1,
                    border_color=ROW_BORDER_COLOR,
                    corner_radius=6,
                )
                row_frame.pack(fill="x", pady=3, padx=4)

                ctk.CTkLabel(
                    row_frame,
                    text=attr.title(),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    text_color=PROFILE_ATTR_DEFAULT_COLOR,
                    width=130,
                    anchor="w",
                ).pack(side="left", padx=(8, 4), pady=6)

                val_var = tk.IntVar(value=min_val)
                val_label = ctk.CTkLabel(
                    row_frame,
                    text=str(min_val),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    text_color=SEARCH_CHIP_TEXT_COLOR,
                    width=22,
                    anchor="e",
                )

                def _on_slide(
                    v: float,
                    a: str = attr,
                    lbl: ctk.CTkLabel = val_label,
                ) -> None:
                    iv = round(v)
                    working_criteria[a] = iv
                    lbl.configure(text=str(iv))

                ctk.CTkSlider(
                    row_frame,
                    from_=CRITERIA_SLIDER_MIN,
                    to=CRITERIA_SLIDER_MAX,
                    variable=val_var,
                    width=110,
                    command=_on_slide,
                    button_color=OPERATION_BUTTON_COLOR,
                    button_hover_color=OPERATION_BUTTON_HOVER_COLOR,
                    progress_color=OPERATION_BUTTON_COLOR,
                ).pack(side="left", padx=4)
                val_label.pack(side="left", padx=(2, 4))

                def _remove(a: str = attr) -> None:
                    del working_criteria[a]
                    refresh_right()
                    refresh_left_buttons()

                ctk.CTkButton(
                    row_frame,
                    text="\u2715",
                    width=26,
                    height=26,
                    corner_radius=13,
                    fg_color=STATUS_ERROR_COLOR,
                    hover_color="#c0392b",
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                    command=_remove,
                ).pack(side="right", padx=(4, 6), pady=4)

        def refresh_left_buttons() -> None:
            for a, btn in attr_buttons.items():
                if a in working_criteria:
                    btn.configure(
                        fg_color=OPERATION_BUTTON_COLOR,
                        hover_color=OPERATION_BUTTON_HOVER_COLOR,
                    )
                else:
                    btn.configure(
                        fg_color=WINDOW_CHANGE_BUTTON_COLOR,
                        hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
                    )

        def toggle_attr(a: str) -> None:
            if a in working_criteria:
                del working_criteria[a]
            else:
                working_criteria[a] = CRITERIA_DEFAULT_MIN_VALUE
            refresh_right()
            refresh_left_buttons()

        pos_header = ctk.CTkFrame(left_scroll, fg_color="transparent")
        pos_header.pack(fill="x", padx=4, pady=(6, 10))
        ctk.CTkLabel(
            pos_header,
            text="POSITION",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=OPERATION_BUTTON_COLOR,
            anchor="w",
        ).pack(anchor="w", padx=4, pady=(0, 3))

        def _on_position_change(val: str) -> None:
            if val == "Any":
                working_criteria.pop("POSITION", None)
            else:
                working_criteria["POSITION"] = val  # type: ignore[assignment]

        pos_options = ["Any", *sorted(VALID_POSITIONS)]
        ctk.CTkOptionMenu(
            pos_header,
            values=pos_options,
            variable=position_var,
            fg_color=WINDOW_CHANGE_BUTTON_COLOR,
            button_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            button_hover_color=WINDOW_CHANGE_BUTTON_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            command=_on_position_change,
        ).pack(fill="x", padx=4)

        for group_name, attrs in SEARCH_CRITERIA_GROUPS.items():
            ctk.CTkLabel(
                left_scroll,
                text=group_name.upper(),
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                text_color=OPERATION_BUTTON_COLOR,
                anchor="w",
            ).pack(anchor="w", padx=8, pady=(8, 2))
            for attr in attrs:
                is_active = attr in working_criteria
                btn = ctk.CTkButton(
                    left_scroll,
                    text=attr.title(),
                    font=(FONT_FAMILY, FONT_SIZE_SMALL),
                    height=28,
                    fg_color=OPERATION_BUTTON_COLOR if is_active else WINDOW_CHANGE_BUTTON_COLOR,
                    hover_color=OPERATION_BUTTON_HOVER_COLOR if is_active else WINDOW_CHANGE_BUTTON_HOVER_COLOR,
                    anchor="w",
                    command=lambda a=attr: toggle_attr(a),
                )
                btn.pack(fill="x", padx=4, pady=2)
                attr_buttons[attr] = btn

        refresh_right()

        btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 12))

        def clear_all() -> None:
            working_criteria.clear()
            position_var.set("Any")
            refresh_right()
            refresh_left_buttons()

        ctk.CTkButton(
            btn_row,
            text="Clear All",
            fg_color=STATUS_ERROR_COLOR,
            hover_color="#c0392b",
            width=100,
            command=clear_all,
        ).pack(side="left")

        def apply_criteria() -> None:
            self.search_criteria = dict(working_criteria)
            self._update_criteria_chips()
            self._update_criteria_button()
            dialog.destroy()

        ctk.CTkButton(
            btn_row,
            text="Apply",
            fg_color=OPERATION_BUTTON_COLOR,
            hover_color=OPERATION_BUTTON_HOVER_COLOR,
            width=100,
            command=apply_criteria,
        ).pack(side="right")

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
            corner_radius=ROW_CORNER_RADIUS,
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
            width=ROW_POSITION_BADGE_WIDTH,
            height=ROW_POSITION_BADGE_HEIGHT,
            corner_radius=ROW_POSITION_BADGE_RADIUS,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        ).pack(side="left", padx=(8, 6), pady=ROW_PAD_Y)

        swap_label = ctk.CTkLabel(row, text="", image=self.swap_icon, width=20, height=20, cursor=CURSOR_HAND)
        swap_label.pack(side="left", padx=(0, 10))
        _Tooltip(swap_label, "Change required position for this slot")

        def open_position_dialog(_event: tk.Event) -> str:
            self._open_position_dialog(slot_index, req_pos)
            return "break"

        swap_label.bind("<Button-1>", open_position_dialog)

        has_player_image = bool(assigned_player and player_data and player_data.get("PLAYER IMAGE"))
        avatar_icon = self.loading_icon if (has_player_image and self.loading_icon) else self.user_icon
        avatar_ring_color = get_color_for_position(req_pos) if assigned_player else ROW_BORDER_COLOR
        avatar_ring = ctk.CTkFrame(
            row,
            width=AVATAR_SIZE[0] + 4,
            height=AVATAR_SIZE[1] + 4,
            fg_color="transparent",
            border_width=1,
            border_color=avatar_ring_color,
            corner_radius=ROW_AVATAR_RING_RADIUS,
        )
        avatar_ring.pack(side="left", padx=(0, 10))
        avatar_ring.pack_propagate(flag=False)
        avatar_label = ctk.CTkLabel(avatar_ring, text="", image=avatar_icon)
        avatar_label.pack(expand=True, fill="both")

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
                text_color=PROFILE_ATTR_DEFAULT_COLOR,
            )
            name_label.pack(side="left")
            stats_frame: ctk.CTkFrame = ctk.CTkFrame(row, fg_color="transparent")
            stats_frame.pack(side="right", padx=(0, 12))

            ctk.CTkLabel(
                stats_frame,
                text=f"{evaluated['market_value']}",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color=MARKET_VALUE_COLOR,
            ).pack(anchor="e")

            stars_frame = self._build_stars_frame(stats_frame, evaluated["stars"])
            stars_frame.pack(anchor="e", pady=(2, 0))

            def open_profile(_event: tk.Event) -> None:
                self._show_player_profile(player_data, evaluated)

            for widget in [row, avatar_ring, avatar_label, name_label]:
                widget.bind("<Button-1>", open_profile)
                widget.bind("<Enter>", _on_enter)
                widget.bind("<Leave>", _on_leave)
        else:
            name_label = ctk.CTkLabel(
                row,
                text="+  Assign player",
                font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                text_color=OPERATION_BUTTON_COLOR,
            )
            name_label.pack(side="left")

            def open_assign_dialog(_event: tk.Event) -> None:
                self._open_assign_dialog(slot_index, req_pos)

            for widget in [row, avatar_ring, avatar_label, name_label]:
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

    def _handle_pick_best(self) -> None:
        """Fill empty squad slots with the highest-rated available players and refresh UI."""
        try:
            self.squad_selector.pick_best_players_for_tactic()
            self._refresh_ui()
            show_status(self.status_label, self.after, "Best eleven picked successfully.")
        except SquadSelectionError as exc:
            show_status(self.status_label, self.after, f"Pick best failed: {exc}", is_error=True)

    def _refresh_ui(self) -> None:
        """Redraw both the pitch nodes and the squad list based on current state."""
        formation_text = self._resolve_formation_label()
        if formation_text:
            self.update_formation(formation_text)

        self._draw_pitch_nodes()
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

            self.pitch_canvas.create_text(
                x, y, text=node.position, fill="#ffffff", font=(FONT_FAMILY, font_size, "bold"), tags=(tag, "node")
            )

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

    def _create_player_row(  # noqa: PLR0915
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
            corner_radius=ROW_CORNER_RADIUS,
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
            width=ROW_POSITION_BADGE_WIDTH,
            height=ROW_POSITION_BADGE_HEIGHT,
            corner_radius=ROW_POSITION_BADGE_RADIUS,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        ).pack(side="left", padx=(8, 6), pady=ROW_PAD_Y)

        swap_label = ctk.CTkLabel(row, text="", image=self.swap_icon, width=20, height=20, cursor=CURSOR_HAND)
        swap_label.pack(side="left", padx=(0, 10))
        _Tooltip(swap_label, "Change required position for this slot")

        def open_position_dialog(_event: tk.Event) -> str:
            self._open_position_dialog(slot_index, req_pos)
            return "break"

        swap_label.bind("<Button-1>", open_position_dialog)

        has_player_image = bool(assigned_player and player_data and player_data.get("PLAYER IMAGE"))
        avatar_icon = self.loading_icon if (has_player_image and self.loading_icon) else self.user_icon
        avatar_ring_color = get_color_for_position(req_pos) if assigned_player else ROW_BORDER_COLOR
        avatar_ring = ctk.CTkFrame(
            row,
            width=AVATAR_SIZE[0] + 4,
            height=AVATAR_SIZE[1] + 4,
            fg_color="transparent",
            border_width=1,
            border_color=avatar_ring_color,
            corner_radius=ROW_AVATAR_RING_RADIUS,
        )
        avatar_ring.pack(side="left", padx=(0, 10))
        avatar_ring.pack_propagate(flag=False)
        avatar_label = ctk.CTkLabel(avatar_ring, text="", image=avatar_icon)
        avatar_label.pack(expand=True, fill="both")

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
                text_color=PROFILE_ATTR_DEFAULT_COLOR,
            )
            name_label.pack(side="left")
            stats_frame: ctk.CTkFrame = ctk.CTkFrame(row, fg_color="transparent")
            stats_frame.pack(side="right", padx=(0, 12))

            ctk.CTkLabel(
                stats_frame,
                text=f"€{evaluated['market_value']}",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color=MARKET_VALUE_COLOR,
            ).pack(anchor="e")

            stars_frame = self._build_stars_frame(stats_frame, evaluated["stars"])
            stars_frame.pack(anchor="e", pady=(2, 0))
        else:
            name_label = ctk.CTkLabel(
                row,
                text="+  Assign player",
                font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                text_color=OPERATION_BUTTON_COLOR,
            )
            name_label.pack(side="left")

        def open_assign_dialog(_event: tk.Event) -> None:
            self._open_assign_dialog(slot_index, req_pos)

        for widget in [row, avatar_ring, avatar_label, name_label]:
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
                fg_color=TOOLTIP_BG_COLOR,
                hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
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

    def _show_player_profile(
        self,
        player_data: dict[str, Any] | None,
        evaluated: dict[str, Any] | None,
        *,
        origin: str = "tactical",
    ) -> None:
        """Hide the current view and render the full-height compact profile matrix."""
        if not player_data or not evaluated:
            return

        self._profile_origin = origin

        if origin in ("search", "watchlist") and hasattr(self, "search_view_frame") and self.search_view_frame:
            with contextlib.suppress(tk.TclError):
                self.search_view_frame.grid_forget()
        else:
            try:
                self.left_div.grid_forget()
                self.right_div.grid_forget()
            except tk.TclError:
                pass

        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()

        back_text = {"search": "\u2190 Back to Search", "watchlist": "\u2190 Back to Watchlist"}.get(
            origin, "\u2190 Back to Tactical Pitch"
        )
        self.full_profile_frame = build_profile_container(self.main_container)
        top_bar = build_profile_top_bar(self.full_profile_frame, self._close_player_profile, button_text=back_text)

        player_id = int(player_data.get("ID", 0))
        is_watching = self._is_in_watchlist(player_id)
        self._profile_watch_btn = ctk.CTkButton(
            top_bar,
            text="\u2605  Watching" if is_watching else "\u2606  Watchlist",
            width=130,
            height=30,
            corner_radius=6,
            fg_color=WATCHLIST_STAR_ACTIVE_COLOR if is_watching else WINDOW_CHANGE_BUTTON_COLOR,
            text_color="#1a1a1a" if is_watching else PROFILE_ATTR_DEFAULT_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_HOVER_COLOR,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            command=lambda pid=player_id: self._toggle_watchlist_profile(pid),
        )
        self._profile_watch_btn.pack(side="left", padx=(12, 0))

        ctk.CTkButton(
            top_bar,
            text="\u270f  Edit Player",
            width=120,
            height=30,
            corner_radius=6,
            fg_color=PROFILE_EDIT_BTN_COLOR,
            hover_color=PROFILE_EDIT_BTN_HOVER,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            command=lambda: self._open_player_edit_dialog(player_data, origin),
        ).pack(side="left", padx=(8, 0))

        profile_fallback = self.avatar_fallback_large or self.user_icon

        def apply_avatar(label: ctk.CTkLabel, img: ctk.CTkImage | None) -> None:
            apply_avatar_image(
                label,
                img,
                user_icon=profile_fallback,
                avatar_image_refs=self.avatar_image_refs,
            )

        build_profile_header(
            self.full_profile_frame,
            player_data,
            evaluated,
            get_position_color=get_color_for_position,
            load_large_image_async=self._load_large_player_image_async,
            apply_avatar_image=apply_avatar,
            user_icon=profile_fallback,
        )
        build_profile_attributes(
            self.full_profile_frame,
            player_data,
            get_attr_color=get_profile_attribute_color,
        )

    def _close_player_profile(self) -> None:
        """Tear down the profile frame and restore the previously active view."""
        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            self.full_profile_frame.destroy()
            self.full_profile_frame = None

        if getattr(self, "_profile_origin", "tactical") in ("search", "watchlist"):
            if hasattr(self, "search_view_frame") and self.search_view_frame:
                try:
                    self.search_view_frame.grid(row=0, column=0, columnspan=2, sticky="nsew")
                except tk.TclError:
                    if self._profile_origin == "watchlist":
                        self._open_watchlist_frame()
                    else:
                        self._open_search_frame()
            elif self._profile_origin == "watchlist":
                self._open_watchlist_frame()
            else:
                self._open_search_frame()
        else:
            try:
                self.left_div.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
                self.right_div.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
            except tk.TclError:
                pass

    def _open_tactical_view(self) -> None:
        """Bring the tactical view to focus, closing any search or profile overlays."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass
        if hasattr(self, "search_view_frame") and self.search_view_frame:
            with contextlib.suppress(tk.TclError):
                self.search_view_frame.destroy()
            self.search_view_frame = None
        if hasattr(self, "full_profile_frame") and self.full_profile_frame:
            with contextlib.suppress(tk.TclError):
                self.full_profile_frame.destroy()
            self.full_profile_frame = None
        try:
            self.left_div.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
            self.right_div.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        except tk.TclError:
            pass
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

    def _open_slot_picker(self, player_data: dict, position: str) -> None:
        """Show available formation slots for the player's position and assign on click."""
        full_name = f"{player_data.get('NAME', '')} {player_data.get('SURNAME', '')}".strip()
        pos_color = get_color_for_position(position)

        dialog = ctk.CTkToplevel(self)
        dialog.title("Assign to Squad")
        dialog.geometry("320x340")
        prepare_dialog(dialog, self)

        hdr = ctk.CTkFrame(dialog, fg_color=FILE_GROUP_BG_COLOR, corner_radius=8)
        hdr.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(
            hdr,
            text=full_name,
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color=PROFILE_ATTR_DEFAULT_COLOR,
        ).pack(side="left", padx=(12, 8), pady=10)

        ctk.CTkLabel(
            hdr,
            text=f"  {position}  ",
            fg_color=pos_color,
            text_color="#ffffff",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=4,
        ).pack(side="left", pady=10)

        if not self.squad_selector.selected_tactic:
            ctk.CTkLabel(
                dialog,
                text="No formation loaded.\nLoad or select a tactic first.",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color=MARKET_VALUE_COLOR,
                justify="center",
            ).pack(expand=True, pady=20)
            ctk.CTkButton(dialog, text="Close", command=dialog.destroy).pack(pady=(0, 12))
            return

        available = self.squad_selector.get_available_slots_for_position(position)

        if not available:
            ctk.CTkLabel(
                dialog,
                text=f"No empty {position} slots available.\nAll matching slots are filled.",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                text_color=MARKET_VALUE_COLOR,
                justify="center",
            ).pack(expand=True, pady=20)
            ctk.CTkButton(dialog, text="Close", command=dialog.destroy).pack(pady=(0, 12))
            return

        ctk.CTkLabel(
            dialog,
            text="Select a slot:",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=MARKET_VALUE_COLOR,
        ).pack(anchor="w", padx=16, pady=(4, 4))

        scroll = ctk.CTkScrollableFrame(dialog, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 4))

        status_lbl = ctk.CTkLabel(dialog, text="", font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color=STATUS_ERROR_COLOR)
        status_lbl.pack(fill="x", padx=12)

        def assign(slot_idx: int) -> None:
            parts = full_name.split(" ", 1)
            first = parts[0]
            last = parts[1] if len(parts) > 1 else ""
            try:
                self.squad_selector.assign_player_to_slot(slot_idx, first, last)
                self._refresh_ui()
                show_status(self.status_label, self.after, f"Assigned {full_name} to slot {slot_idx + 1} ({position})")
                dialog.destroy()
            except (PlayerNotFoundError, SquadAssignmentError) as exc:
                status_lbl.configure(text=str(exc))

        for slot_idx in available:
            ctk.CTkButton(
                scroll,
                text=f"Slot {slot_idx + 1}  \u2014  {position}",
                fg_color=WINDOW_CHANGE_BUTTON_COLOR,
                hover_color=OPERATION_BUTTON_COLOR,
                anchor="w",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                command=lambda si=slot_idx: assign(si),
            ).pack(fill="x", pady=3)

        ctk.CTkButton(
            dialog,
            text="Cancel",
            fg_color=FILE_GROUP_BG_COLOR,
            hover_color=WINDOW_CHANGE_BUTTON_COLOR,
            command=dialog.destroy,
        ).pack(fill="x", padx=12, pady=(0, 12))


if __name__ == "__main__":
    app = ScoutIQ()
    app.mainloop()
