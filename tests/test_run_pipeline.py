import sys
from unittest.mock import patch

import duckdb
import pytest

from src.pipeline import run_pipeline

SEASON = "20232024"

# everything main() calls after the schedule step, replaced so the test never
# touches the API, the real warehouse or the boxscore JSON
LATER_STEPS = [
	"create_staging_schema",
	"transform_regular_season",
	"transform_playoffs",
	"create_analytics_schema",
	"build_team_stats",
	"extract_boxscores_for_season",
	"load_boxscores_for_season",
	"build_game_logs",
]


@pytest.fixture
def warehouse(tmp_path, monkeypatch):
	path = tmp_path / "nhl.duckdb"
	conn = duckdb.connect(str(path))
	conn.execute("""
        CREATE SCHEMA raw; CREATE SCHEMA staging;
        CREATE TABLE raw.games (game_id BIGINT, season INTEGER);
        CREATE TABLE staging.regular_season_games (season INTEGER);
        CREATE TABLE staging.playoff_games (season INTEGER);
    """)
	conn.close()

	monkeypatch.setattr(run_pipeline, "WAREHOUSE_PATH", path)
	monkeypatch.setattr(sys, "argv", ["run_pipeline", "--season", SEASON])
	for name in LATER_STEPS:
		monkeypatch.setattr(run_pipeline, name, lambda *args, **kwargs: None)
	return path


def registered_seasons(path):
	conn = duckdb.connect(str(path))
	seasons = [row[0] for row in conn.execute("SELECT season FROM raw.pipeline_runs").fetchall()]
	conn.close()
	return seasons


def test_season_with_games_is_registered(warehouse):
	def load_one_game(team, season):
		conn = duckdb.connect(str(warehouse))
		conn.execute("INSERT INTO raw.games VALUES (2023020001, ?)", [season])
		conn.close()

	with patch.object(run_pipeline, "fetch_teams_for_season", return_value=["SJS"]):
		with patch.object(run_pipeline, "run_extract"):
			with patch.object(run_pipeline, "run_load", side_effect=load_one_game):
				run_pipeline.main()

	assert registered_seasons(warehouse) == [SEASON]


def test_season_with_no_games_is_not_registered(warehouse):
	with patch.object(run_pipeline, "fetch_teams_for_season", return_value=["SJS"]):
		with patch.object(run_pipeline, "run_extract"):
			with patch.object(run_pipeline, "run_load"):
				with pytest.raises(RuntimeError):
					run_pipeline.main()

	assert registered_seasons(warehouse) == []


def test_already_loaded_season_skips_schedule_step(warehouse):
	conn = duckdb.connect(str(warehouse))
	run_pipeline.create_pipeline_runs_table(conn)
	run_pipeline.register_pipeline_run(conn, SEASON)
	conn.close()

	with patch.object(run_pipeline, "fetch_teams_for_season") as fetch_teams:
		with patch.object(run_pipeline, "run_extract") as run_extract:
			run_pipeline.main()

	fetch_teams.assert_not_called()
	run_extract.assert_not_called()
