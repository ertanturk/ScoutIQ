"""Helper utilities for the ScoutIQ UI."""

from __future__ import annotations

import tkinter as tk
from contextlib import suppress
from typing import Any, Callable

import customtkinter as ctk
from PIL import Image, ImageTk

from app.node import COLOR_MAP
from app.ui_constants import (
    ALLOWED_IMAGE_SCHEMES,
    DIALOG_TOPMOST,
    FILE_GROUP_BG_COLOR,
    FONT_FAMILY,
    FONT_SIZE_H1,
    FONT_SIZE_SMALL,
    LOW_RATING_BORDER_COLOR,
    OPERATION_BUTTON_COLOR,
    PROFILE_AGE_VALUE_COLOR,
    PROFILE_ATTR_DEFAULT_COLOR,
    PROFILE_ATTR_GRID_COLS,
    PROFILE_ATTR_HIGH_ERROR_THRESHOLD,
    PROFILE_ATTR_HIGH_WARNING_THRESHOLD,
    PROFILE_ATTR_LOW_ERROR_THRESHOLD,
    PROFILE_ATTR_LOW_MAX,
    PROFILE_ATTR_LOW_WARNING_THRESHOLD,
    PROFILE_BACK_BUTTON_COLOR,
    PROFILE_BACK_BUTTON_HOVER_COLOR,
    PROFILE_CARD_BG_COLOR,
    PROFILE_CARD_BORDER_COLOR,
    PROFILE_HEADER_BORDER_COLOR,
    PROFILE_KEY_LABEL_COLOR,
    PROFILE_MV_LABEL_COLOR,
    PROFILE_MV_VALUE_COLOR,
    PROFILE_SECTION_TITLE_COLOR,
    PROFILE_STRUCTURAL_KEYS,
    RIGHT_PANEL_BG_COLOR,
    ROW_BORDER_COLOR,
    STATUS_CLEAR_DELAY_MS,
    STATUS_ERROR_COLOR,
    STATUS_SUCCESS_COLOR,
    TOOLTIP_BG_COLOR,
    TOOLTIP_OFFSET_X,
    TOOLTIP_OFFSET_Y,
    TOOLTIP_OVERRIDE_REDIRECT,
    TOOLTIP_PAD_X,
    TOOLTIP_PAD_Y,
    TOOLTIP_TEXT_COLOR,
)


class _Tooltip:
    """Lightweight tooltip that follows the cursor and appears on widget hover."""

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self.widget = widget
        self.text = text
        self._window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _event: tk.Event | None = None) -> None:
        if self._window:
            return
        x = self.widget.winfo_rootx() + TOOLTIP_OFFSET_X
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + TOOLTIP_OFFSET_Y
        self._window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(TOOLTIP_OVERRIDE_REDIRECT)
        tw.wm_geometry(f"+{x}+{y}")
        tw.configure(bg=TOOLTIP_BG_COLOR)
        tk.Label(
            tw,
            text=self.text,
            background=TOOLTIP_BG_COLOR,
            foreground=TOOLTIP_TEXT_COLOR,
            relief="flat",
            padx=TOOLTIP_PAD_X,
            pady=TOOLTIP_PAD_Y,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
        ).pack()

    def _hide(self, _event: tk.Event | None = None) -> None:
        if self._window:
            self._window.destroy()
            self._window = None


def prepare_dialog(dialog: ctk.CTkToplevel, parent: tk.Wm) -> None:
    """Configure the dialog to avoid platform-specific Tk errors."""
    with suppress(tk.TclError):
        dialog.transient(parent)
    dialog.configure(fg_color=RIGHT_PANEL_BG_COLOR)
    with suppress(tk.TclError):
        dialog.attributes("-topmost", DIALOG_TOPMOST)

    def finalize_dialog() -> None:
        with suppress(tk.TclError):
            dialog.lift()
        with suppress(tk.TclError):
            dialog.grab_set()
        with suppress(tk.TclError):
            dialog.focus_force()

    dialog.after(10, finalize_dialog)


def make_avatar_placeholder(
    size: tuple[int, int],
    bg_color: str,
    icon_pil: Image.Image,
) -> ctk.CTkImage:
    """Composite the icon onto a solid UI-coloured background to create a styled fallback avatar."""
    w, h = size
    r, g, b = int(bg_color[1:3], 16), int(bg_color[3:5], 16), int(bg_color[5:7], 16)
    base = Image.new("RGBA", (w, h), (r, g, b, 255))
    icon_side = int(min(w, h) * 0.62)
    icon_scaled = icon_pil.resize((icon_side, icon_side), Image.Resampling.LANCZOS).convert("RGBA")
    x_off = (w - icon_side) // 2
    y_off = (h - icon_side) // 2
    base.paste(icon_scaled, (x_off, y_off), icon_scaled)
    return ctk.CTkImage(light_image=base, dark_image=base, size=size)


def resize_pitch_image(
    pitch_base_image: Image.Image | None,
    width: int,
    height: int,
) -> ImageTk.PhotoImage | None:
    """Resize and cache the pitch background image for the current canvas size."""
    if not pitch_base_image:
        return None
    safe_width = max(10, int(width))
    safe_height = max(10, int(height))
    resized = pitch_base_image.resize((safe_width, safe_height))
    return ImageTk.PhotoImage(resized)


def is_allowed_image_url(url: str) -> bool:
    """Validate image URL scheme for remote fetching."""
    return url.split(":", 1)[0] in ALLOWED_IMAGE_SCHEMES


def apply_avatar_image(
    avatar_label: ctk.CTkLabel,
    image: ctk.CTkImage | None,
    *,
    user_icon: ctk.CTkImage | None,
    avatar_image_refs: dict[ctk.CTkLabel, ctk.CTkImage],
) -> None:
    """Apply a player image to the avatar label if available."""
    if not avatar_label.winfo_exists():
        return
    if image is None:
        avatar_label.configure(image=user_icon, text="")
        avatar_image_refs.pop(avatar_label, None)
        return
    avatar_label.configure(image=image, text="")
    avatar_image_refs[avatar_label] = image


def show_status(
    status_label: ctk.CTkLabel,
    schedule_after: Callable[[int, Callable[[], None]], Any],
    message: str,
    *,
    is_error: bool = False,
) -> None:
    """Display a temporary status notification in the UI status bar."""
    color = STATUS_ERROR_COLOR if is_error else STATUS_SUCCESS_COLOR
    status_label.configure(text=f"  {message}", text_color=color)
    schedule_after(STATUS_CLEAR_DELAY_MS, lambda: status_label.configure(text=""))


def get_profile_attribute_color(value: str) -> str:
    """Return the themed color for a profile attribute value."""
    cleaned = "".join(c for c in value if c.isdigit() or c == ".")
    if not cleaned:
        return PROFILE_ATTR_DEFAULT_COLOR
    try:
        num = float(cleaned)
    except ValueError:
        return PROFILE_ATTR_DEFAULT_COLOR

    if num <= PROFILE_ATTR_LOW_MAX:
        if num < PROFILE_ATTR_LOW_ERROR_THRESHOLD:
            color = STATUS_ERROR_COLOR
        elif num < PROFILE_ATTR_LOW_WARNING_THRESHOLD:
            color = LOW_RATING_BORDER_COLOR
        else:
            color = OPERATION_BUTTON_COLOR
    elif num < PROFILE_ATTR_HIGH_ERROR_THRESHOLD:
        color = STATUS_ERROR_COLOR
    elif num < PROFILE_ATTR_HIGH_WARNING_THRESHOLD:
        color = LOW_RATING_BORDER_COLOR
    else:
        color = OPERATION_BUTTON_COLOR

    return color


def get_color_for_position(position: str) -> str:
    """Resolve the exact hex color for a position."""
    for pos_tuple, hex_color in COLOR_MAP.items():
        if position in pos_tuple:
            return hex_color
    return "#555555"


def build_profile_container(main_container: ctk.CTkFrame) -> ctk.CTkFrame:
    """Build the root profile container and configure its layout."""
    frame = ctk.CTkFrame(
        main_container,
        fg_color=RIGHT_PANEL_BG_COLOR,
        corner_radius=8,
        border_width=1,
        border_color=ROW_BORDER_COLOR,
    )
    frame.grid(row=0, column=0, columnspan=2, sticky="nsew")

    # Enforce full vertical stretching for row 2 (the attributes grid container)
    frame.grid_rowconfigure(2, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    return frame


def build_profile_top_bar(
    parent: ctk.CTkFrame,
    on_close: Callable[[], None],
    *,
    button_text: str = "← Back to Tactical Pitch",
) -> ctk.CTkFrame:
    """Render the profile top navigation bar and return the top_bar frame."""
    top_bar = ctk.CTkFrame(parent, fg_color="transparent", height=40)
    top_bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 0))

    ctk.CTkButton(
        top_bar,
        text=button_text,
        width=160,
        height=30,
        corner_radius=6,
        fg_color=PROFILE_BACK_BUTTON_COLOR,
        hover_color=PROFILE_BACK_BUTTON_HOVER_COLOR,
        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        command=on_close,
    ).pack(side="left")
    return top_bar


def build_profile_header(  # noqa: PLR0913
    parent: ctk.CTkFrame,
    player_data: dict[str, Any],
    evaluated: dict[str, Any],
    *,
    get_position_color: Callable[[str], str],
    load_large_image_async: Callable[[str, Callable[[ctk.CTkImage | None], None]], None],
    apply_avatar_image: Callable[[ctk.CTkLabel, ctk.CTkImage | None], None],
    user_icon: ctk.CTkImage | None,
) -> None:
    """Render the profile header banner with avatar and summary widgets."""
    header_banner = ctk.CTkFrame(
        parent,
        fg_color=FILE_GROUP_BG_COLOR,
        border_width=1,
        border_color=PROFILE_HEADER_BORDER_COLOR,
        corner_radius=8,
    )
    header_banner.grid(row=1, column=0, sticky="ew", padx=16, pady=10)

    avatar_frame = ctk.CTkFrame(header_banner, fg_color="transparent", width=120, height=120)
    avatar_frame.pack(side="left", padx=20, pady=16)
    avatar_frame.pack_propagate(flag=False)

    big_avatar_label = ctk.CTkLabel(avatar_frame, text="")
    big_avatar_label.pack(expand=True, fill="both")

    avatar_url = player_data.get("PLAYER IMAGE")
    if avatar_url:
        load_large_image_async(avatar_url, lambda img: apply_avatar_image(big_avatar_label, img))
    else:
        big_avatar_label.configure(image=user_icon)

    meta_summary_frame = ctk.CTkFrame(header_banner, fg_color="transparent")
    meta_summary_frame.pack(side="left", fill="y", pady=16, padx=16)

    title_line = ctk.CTkFrame(meta_summary_frame, fg_color="transparent")
    title_line.pack(expand=True, anchor="w")

    full_name = f"{player_data.get('NAME', '')} {player_data.get('SURNAME', '')}".strip()
    ctk.CTkLabel(
        title_line,
        text=full_name,
        font=(FONT_FAMILY, FONT_SIZE_H1, "bold"),
        text_color=PROFILE_ATTR_DEFAULT_COLOR,
        anchor="w",
    ).pack(side="left")

    position_val = player_data.get("POSITION", "N/A")
    position_node_color = get_position_color(position_val)

    ctk.CTkLabel(
        title_line,
        text=f"  {position_val.upper()}  ",
        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        text_color="#ffffff",
        fg_color=position_node_color,
        corner_radius=4,
    ).pack(side="left", padx=12)

    market_val = evaluated.get("market_value", "—")
    if market_val != "—" and not market_val.startswith("€"):
        market_val = f"€{market_val}"

    mv_right_frame = ctk.CTkFrame(header_banner, fg_color="transparent")
    mv_right_frame.pack(side="right", padx=(40, 24), pady=16)

    ctk.CTkLabel(
        mv_right_frame,
        text="ESTIMATED MARKET VALUE",
        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        text_color=PROFILE_MV_LABEL_COLOR,
        anchor="center",
    ).pack(anchor="center")

    ctk.CTkLabel(
        mv_right_frame,
        text=market_val,
        font=(FONT_FAMILY, 32, "bold"),
        text_color=PROFILE_MV_VALUE_COLOR,
        anchor="center",
    ).pack(anchor="center", pady=(2, 0))

    age_right_frame = ctk.CTkFrame(header_banner, fg_color="transparent")
    age_right_frame.pack(side="right", padx=(24, 0), pady=16)

    ctk.CTkLabel(
        age_right_frame,
        text="AGE",
        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        text_color=PROFILE_MV_LABEL_COLOR,
        anchor="center",
    ).pack(anchor="center")

    age_val = next((str(v) for k, v in player_data.items() if k.upper() == "AGE"), "N/A")
    ctk.CTkLabel(
        age_right_frame,
        text=age_val,
        font=(FONT_FAMILY, 32, "bold"),
        text_color=PROFILE_AGE_VALUE_COLOR,
        anchor="center",
    ).pack(anchor="center", pady=(2, 0))


def build_profile_attributes(
    parent: ctk.CTkFrame,
    player_data: dict[str, Any],
    *,
    get_attr_color: Callable[[str], str],
) -> None:
    """Render the attributes grid within the profile view."""
    attr_outer = ctk.CTkFrame(
        parent,
        fg_color=FILE_GROUP_BG_COLOR,
        border_width=1,
        border_color=ROW_BORDER_COLOR,
        corner_radius=8,
    )
    attr_outer.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 16))
    attr_outer.grid_rowconfigure(1, weight=1)
    attr_outer.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(
        attr_outer,
        text="PLAYER ATTRIBUTES",
        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        text_color=PROFILE_SECTION_TITLE_COLOR,
        anchor="w",
    ).grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))

    attr_grid = ctk.CTkFrame(attr_outer, fg_color="transparent")
    attr_grid.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))

    cols = PROFILE_ATTR_GRID_COLS
    for col in range(cols):
        attr_grid.grid_columnconfigure(col, weight=1, uniform="equal")

    cards_data: list[tuple[str, Any]] = []
    for key, val in player_data.items():
        if key.upper().strip() in PROFILE_STRUCTURAL_KEYS or not val:
            continue
        cards_data.append((key, val))

    total_rows = (len(cards_data) + cols - 1) // cols
    for row in range(total_rows):
        attr_grid.grid_rowconfigure(row, weight=1, uniform="equal")

    for grid_idx, (key, val) in enumerate(cards_data):
        c_target = grid_idx % cols
        r_target = grid_idx // cols

        item_card = ctk.CTkFrame(
            attr_grid,
            fg_color=PROFILE_CARD_BG_COLOR,
            border_width=1,
            border_color=PROFILE_CARD_BORDER_COLOR,
            corner_radius=4,
        )
        item_card.grid(row=r_target, column=c_target, sticky="nsew", padx=4, pady=3)

        ctk.CTkLabel(
            item_card,
            text=str(key),
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=PROFILE_KEY_LABEL_COLOR,
            anchor="w",
        ).pack(side="left", padx=10, pady=4, fill="x", expand=True)

        ctk.CTkLabel(
            item_card,
            text=str(val),
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color=get_attr_color(str(val)),
            anchor="e",
        ).pack(side="right", padx=10, pady=4)
