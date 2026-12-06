# NHL Data Platform

A personal data engineering project that extracts, transforms and analyzes NHL data, with the goal of building ML models to predict game outcomes and player performance.

## Overview

This project follows a modern data pipeline architecture:

```
NHL API → Extract → Raw (JSON) → Load → DuckDB (raw) → Transform → DuckDB (staging + analytics)
```

**Current state:** the data layer is complete for seasons 2010-11 to 2025-26: schedules, team boxscores and player boxscores (skaters and goalies) for regular season and playoffs, organised into tidy per-game logs ready for analysis and ML. See [`docs/data-dictionary.md`](docs/data-dictionary.md) for every table, grain and caveat.

| | |
|---|---|
| Seasons | 16 (2010-11 to 2025-26) |
| Games with full boxscores | 20,591 (regular season + playoffs) |
| Analytics tables | team, skater and goalie game logs, team season stats |
| Tests | 48 (pytest) |

**ML so far:** a baseline and an Elo rating model for game outcomes, both scored on the 2024-25 and 2025-26 regular seasons (see [ML results](#ml-results)).

**Planned:** form features (rolling averages over past games), a logistic regression and player performance models.

## Data Quality

- **Idempotent loads:** every load deletes a game's rows before inserting them, so rerunning never duplicates data. `raw.pipeline_runs` records which seasons already have their schedule loaded, and those skip the schedule step.
- **Polite extraction:** boxscores are fetched with 2 parallel workers, retries and atomic writes (more workers trigger HTTP 429 from the API).
- **Validation:** `make validate` checks the warehouse after every load, for example that every finished game has a boxscore, every boxscore has exactly two teams, and boxscore goals match the schedule score.
- **Tests:** 48 pytest tests cover every step: team and schedule extraction, boxscore extraction with its retries, loading, `pipeline_runs`, the staging transforms, team stats, game logs, the validation checks and the pipeline's rerun logic. They run on a throwaway DuckDB (in memory or in a temp folder) and never call the API (`make test`).

## ML results

The task is to predict whether the home team wins a regular season game, using only what was known before puck drop. Every model is scored on the same test set: all regular season games of 2024-25 and 2025-26 (2,624 games). Earlier seasons are only used for training and tuning.

| Model | Accuracy | Log loss | Brier score |
|---|---|---|---|
| Baseline: home team always wins | 0.542 | 0.690 | 0.248 |
| Elo rating | 0.553 | 0.679 | 0.243 |

A coin flip gives a log loss of 0.693 and a Brier score of 0.25. Hockey has a lot of randomness (few goals, hot goalies, overtime and shootouts), and public models that also use shot data stay around 60 to 64% accuracy. Log loss and Brier score are the main metrics because they reward honest probabilities. Accuracy on 2,624 games can move about a point by chance alone.

**Baseline** (`notebooks/01_baseline.ipynb`) predicts the home win rate of the training seasons (54.1%) for every game.

**Elo** (`notebooks/02_elo.ipynb`) gives every team a rating that starts at 1500 and is updated after each game, in date order, so a prediction only ever uses games played before it. The win probability comes from the rating difference plus a home advantage. The method and its parameters follow Neil Paine's [NHL Elo methodology](https://neilpaine.substack.com/p/how-my-nhl-elo-ratings-and-forecast) (2021): K = 6, 70% of each rating carried over between seasons with the other 30% pulled toward 1505, and 1490 for expansion teams (VGK, SEA). Relocated franchises keep their rating (ATL to WPG, PHX and ARI to UTA). Playoff games and margin of victory are not used yet.

The article adds 50 points for home advantage. That gives two equal teams a 57.1% chance for the home side, but home teams won 54.3% of the training games. I tested four values (20, 30, 40 and 50) on the 15,298 regular season games from 2011-12 to 2023-24, leaving out 2010-11 because every team still starts at 1500 there, and kept the one with the lowest training log loss. The test seasons played no part in the choice.

| Home advantage | Training log loss | Mean predicted home win |
|---|---|---|
| 50 (article) | 0.6734 | 57.0% |
| 40 | 0.6722 | 55.6% |
| **30** | **0.6718** | **54.2%** |
| 20 | 0.6723 | 52.8% |

With 30 points the average predicted home win matches the real rate, so the model uses 30. Compared with the article's 50, it improves the test log loss (0.680 to 0.679) and Brier score (0.2436 to 0.2429). Accuracy goes from 0.566 to 0.553, a change within the noise of a 2,624 game test set, coming from close games where the model now leans to the away team.

## Project Structure

```
nhl-data-platform/
├── data/
│   └── raw/                   # raw JSON files from the NHL API
│       └── season=XXXX/
│           ├── team=XXX/
│           │   └── schedule.json
│           └── boxscores/
│               └── {game_id}.json
├── src/
│   ├── extract/
│   │   ├── extract_schedule.py    # fetch schedule data from NHL API
│   │   ├── extract_teams.py       # fetch teams for a given season from NHL API
│   │   └── extract_boxscores.py   # fetch boxscores for every finished game (parallel, retries, skip)
│   ├── load/
│   │   ├── load_raw_to_duckdb.py  # load raw schedule JSON into DuckDB
│   │   ├── load_boxscores_to_duckdb.py  # load boxscores (team, skaters, goalies) into DuckDB
│   │   └── pipeline_runs.py       # track which seasons have their schedule loaded
│   ├── transform/
│   │   ├── transform_games.py     # raw → staging (regular season + playoffs)
│   │   ├── build_team_stats.py    # staging → analytics.team_stats (legacy)
│   │   └── build_game_logs.py     # boxscores → team/skater/goalie game logs + season stats
│   └── pipeline/
│       ├── run_pipeline.py        # orchestrates extract, load and transform for a full season
│       └── validate.py            # consistency checks over the warehouse
├── notebooks/
│   ├── 01_baseline.ipynb      # home-win baseline, scored on the test seasons
│   └── 02_elo.ipynb           # Elo ratings, tuning and test scores
├── tests/                     # pytest, throwaway DuckDB, no network
├── docs/
│   └── data-dictionary.md     # tables, grain, columns, caveats
├── warehouse/
│   └── nhl.duckdb             # local DuckDB database
└── Makefile                   # common commands
```

## Database Layers

| Schema | Description |
|--------|-------------|
| `raw` | Data as-is from the NHL API |
| `staging` | Cleaned and typed data (regular season + playoffs separated) |
| `analytics` | Per-game logs (team, skater, goalie) and season stats, ready for analysis and ML |

## Getting Started

**Install dependencies:**
```bash
make install
```

**Run the full pipeline for a season:**
```bash
make pipeline SEASON=20232024
```

This fetches all teams for the season, extracts and loads schedule data and boxscores, builds the game logs, and prints a summary of regular season and playoff games loaded. Seasons already in `raw.pipeline_runs` skip the schedule extract and load. Boxscores already on disk are not downloaded again, but the boxscore load and the game logs are rebuilt on every run.

**Build the whole warehouse (2010-11 to 2025-26) and check it:**
```bash
make all-seasons
make validate
```

## Available Make Commands

| Command | Description |
|---------|-------------|
| `make install` | Install dependencies |
| `make pipeline SEASON=X` | Run full pipeline for a season (extract + load + transform) |
| `make extract TEAM=X SEASON=X` | Extract only (single team) |
| `make load TEAM=X SEASON=X` | Load only (single team) |
| `make boxscores SEASON=X` | Extract and load boxscores for a season |
| `make all-seasons` | Run the full pipeline for 2010-11 to 2025-26 |
| `make validate` | Run data consistency checks on the warehouse |
| `make format` | Format code with ruff |
| `make lint` | Lint code with ruff |
| `make test` | Run tests |
| `make clean-db` | Delete the local DuckDB database |

## Season Format

Seasons follow the NHL format: `YYYYYYYY` (e.g., `20232024` for the 2023-24 season).

## Tech Stack

- **Python:** data extraction and pipeline orchestration
- **DuckDB:** local analytical database
- **pandas, scikit-learn and Jupyter:** models, metrics and notebooks
- **pytest** and **ruff:** tests, linting and formatting
- **NHL API:** public API at `https://api-web.nhle.com/v1`
