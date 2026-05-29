# ScoutIQ

A desktop football scouting application built with Python and CustomTkinter. ScoutIQ allows analysts and coaches to manage tactical formations, evaluate players against positional requirements, and maintain a searchable player database.

---

## Overview

ScoutIQ loads a player dataset from CSV, maps players onto an interactive tactical pitch, and computes position-weighted star ratings for each slot. The interface is structured around three primary views: the tactical pitch, the player search panel, and the player profile.

---

## Features

**Tactical View**

- Interactive pitch canvas with 11 formation nodes, color-coded by positional line
- 13 built-in formation templates (4-3-3, 4-4-2, 4-2-3-1, 3-5-2, and more)
- Per-slot position reassignment with tactic constraint validation
- Assign via node context menu or squad list

> **Key Note:** Due to dynamic pitch rendering, tactics are limited to a maximum of 3 players per central position and 1 player per specific wide position.

**Player Search**

- Name query combined with attribute-minimum criteria (FM-style criteria dialog)
- Per-attribute sliders (1–20) grouped by Technical, Mental, Physical, and Goalkeeping
- Displays players that meet or exceed the search criteria
- Position filter dropdown
- Paginated results (20 per page) with a bounded LRU results cache
- Active criteria displayed as removable chips below the search bar

**Player Profile**

- Full attribute grid with color-coded values
- Inline attribute editing with per-field validation and CSV persistence
- Market value and age displayed prominently

**Watchlist**

- Star toggle on every search result row and profile header
- Dedicated Watchlist view with the same paginated row layout as search
- Persisted to `dataset/watchlist.json` on every change

**Assign from Search**

- Direct slot assignment from any search or watchlist row
- Slot picker lists only empty slots that match the player's position

**Squad Management**

- Save and load squads as JSON (tactic layout + player names)
- Smart randomization fills empty slots with eligible players from the dataset
- Squad summary bar showing total market value and average star rating
- Team statistics dialog with per-attribute average ratings
- Compare tool for side-by-side player and team comparison

---

## Project Structure

```
scoutIQ/
├── main.py                      Entry point
├── app/
│   ├── ui.py                    Main application window
│   ├── ui_helper.py             Reusable UI components (profile builder, tooltips)
│   ├── ui_constants.py          All UI constants and theme values
│   ├── data_handler.py          Dataset loading, search, filter, pagination, update
│   ├── watchlist_manager.py     Watchlist persistence and management
│   ├── image_handler.py         Player profile picture caching and loading
│   ├── compare.py               Player comparison tool
│   ├── squad_selecting.py       Formation templates, slot assignment, randomization
│   ├── squad_loader.py          JSON squad file parsing and validation
│   ├── squad_rating.py          Position-weighted scoring and star rating engine
│   ├── tactic_validation.py     Positional constraint enforcement
│   ├── node.py                  Pitch node layout and position color map
│   └── exceptions.py            Custom exception hierarchy
├── dataset/
│   ├── example_dataset.csv      Player dataset
│   ├── position_weights.json    Per-position attribute weight configuration
│   ├── example_squad_input.json Example saved squad file
│   └── watchlist.json           Persisted watchlist (auto-generated)
│
│
├── image_cache/                 Image cache for player profile pictures
├── tests/                      Unit tests for the application
└── icons/                       UI icon assets (PNG/ICO)
```

---

## Dataset Format

The player CSV contains the following columns:

| Column           | Type         | Notes                                        |
| ---------------- | ------------ | -------------------------------------------- |
| ID               | integer      | Unique player identifier                     |
| NAME, SURNAME    | string       | Used for name search and assignment          |
| AGE              | integer      | Displayed in search rows and profile         |
| POSITION         | string       | One of 15 valid positions (GK, CB, ST, etc.) |
| MARKET VALUE     | integer      | Raw value in currency units                  |
| Attributes (×36) | integer 1–20 | FINISHING, PASSING, PACE, etc.               |
| PLAYER IMAGE     | string       | Remote image URL (loaded asynchronously)     |

Player ratings are computed by multiplying each attribute value by its positional weight from `position_weights.json`, then normalizing to a 1–5 star scale.

---

## Requirements

- Python 3.14 or later
- Dependencies are declared in `pyproject.toml`

Install dependencies using [uv](https://github.com/astral-sh/uv) or pip:

```bash
uv sync
# or
pip install customtkinter pillow rich
```

---

## Usage

```bash
python main.py
```

The application expects the dataset at `dataset/example_dataset.csv` and position weights at `dataset/position_weights.json`. Both paths are configurable in `app/ui_constants.py`.

### Squad file format

Squads are saved and loaded as JSON with the following structure:

```json
{
    "tactic": ["GK", "CB", "CB", "LB", "RB", "CM", "CDM", "CM", "RW", "ST", "LW"],
    "players": ["Player Name", ...]
}
```

> **Key Note:** The tactic array index must directly match the player index in the players array.

> **Note:** The `tactic` field also accepts a formation preset string such as `"4-3-3"`.

---

## Development

Run the test suite:

```bash
pytest
```

Lint and type-check:

```bash
ruff check .
ty check
```

Security scan:

```bash
bandit -r app/
```

Run the application

```bash
python main.py
```

---

## Acknowledgements

- **Academic Context:** This application was developed as a final project for the COMP204 course.
- **Dataset & Weights:** The player datasets and attribute weights (`dataset/position_weights.json`) were generated by a Large Language Model (LLM). They are designed for testing and may not perfectly reflect real-world statistics or player roles.
- **Images:** Player images were sourced from Transfermarkt.
- **Player Names:** Most player names are real-world names sourced from the [football-datasets](https://github.com/salimt/football-datasets) repository.
- **Design Inspiration:** Visual and structural design inspiration was drawn from Stitch AI.
- **UI Development:** AI assistance was utilized to help build and refine the user interface using CustomTkinter; all AI outputs were reviewed and verified by the authors.

---

## Authors

Yiğit Ali Ergül, Ertan Tunç Türk

---

## Contribution Breakdown

### Ertan Tunç Türk

- **Backend Architecture:** Programmed the entire core backend system, including dataset loading and search filtering (`data_handler.py`), squad loading (`squad_loader.py`), tactic validation constraints (`tactic_validation.py`), watchlist persistence (`watchlist_manager.py`), and the asynchronously loaded image caching engine (`image_handler.py`).
- **Algorithmic Logic:** Built the position-weighted scoring and star rating engine (`squad_rating.py`), squad selection and randomization logic (`squad_selecting.py`), side-by-side comparison toolkit (`compare.py`), pitch node layouts (`node.py`), and the custom exceptions framework (`exceptions.py`).

### Yiğit Ali Ergül

- **Project Concept & Design:** Conceived the initial project idea, designed the overall application structure, and defined the business logic and tactical constraints used in the system.
- **User Interface Development:** Engineered the primary desktop window architecture (`ui.py`), implemented the unified application theme configuration (`ui_constants.py`), and developed the reusable UI helper elements (`ui_helper.py`) such as profile builders and interactive tooltips.

---

## UI Previews

### Main Features

|             Tactical View              |            Player Search             |
| :------------------------------------: | :----------------------------------: |
| ![Tactical View](docs/tactic_view.png) | ![Search View](docs/search_view.png) |

|            Player Profile            |               Watchlist View               |
| :----------------------------------: | :----------------------------------------: |
| ![Player View](docs/player_view.png) | ![Watchlist View](docs/watchlist_view.png) |

### Comparison Tools

|                Player Comparison                |               Team Comparison               |
| :---------------------------------------------: | :-----------------------------------------: |
| ![Player Compare](docs/player_compare_view.png) | ![Team Compare](docs/team_compare_view.png) |
