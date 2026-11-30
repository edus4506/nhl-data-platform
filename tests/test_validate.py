import duckdb
import pytest

from src.pipeline.validate import run_checks


@pytest.fixture
def connection():
	conn = duckdb.connect(":memory:")
	conn.execute("CREATE SCHEMA raw; CREATE SCHEMA analytics;")
	conn.execute("""
        CREATE TABLE raw.games (
            game_id BIGINT, season INTEGER, game_type INTEGER,
            game_state VARCHAR, home_score INTEGER, away_score INTEGER
        );
        CREATE TABLE raw.boxscore_team (game_id BIGINT, is_home BOOLEAN, goals INTEGER);
        CREATE TABLE raw.boxscore_goalies (game_id BIGINT);
        CREATE TABLE analytics.skater_game_log (game_id BIGINT, player_id BIGINT);
        CREATE TABLE analytics.team_game_log (game_id BIGINT);
    """)
	# one finished 3-2 game in each of the 16 seasons, with a consistent boxscore
	conn.execute("""
        INSERT INTO raw.games
        SELECT i, (2010 + i) * 10000 + 2011 + i, 2, 'OFF', 3, 2 FROM range(16) t(i);
        INSERT INTO raw.boxscore_team
        SELECT game_id, true, home_score FROM raw.games
        UNION ALL SELECT game_id, false, away_score FROM raw.games;
        INSERT INTO raw.boxscore_goalies SELECT game_id FROM raw.games;
        INSERT INTO analytics.skater_game_log SELECT game_id, 1 FROM raw.games;
        INSERT INTO analytics.team_game_log SELECT game_id FROM raw.boxscore_team;
    """)
	yield conn
	conn.close()


def test_run_checks_passes_on_consistent_warehouse(connection):
	assert run_checks(connection) is True


def test_run_checks_fails_when_finished_game_has_no_boxscore(connection, capsys):
	connection.execute("INSERT INTO raw.games VALUES (99, 20232024, 2, 'OFF', 1, 0)")
	assert run_checks(connection) is False
	assert "[FAIL] finished games without boxscore: 1" in capsys.readouterr().out


def test_run_checks_fails_when_goals_do_not_match_score(connection, capsys):
	connection.execute("UPDATE raw.boxscore_team SET goals = 4 WHERE game_id = 0 AND is_home")
	assert run_checks(connection) is False
	assert "[FAIL] boxscore goals != schedule score: 1" in capsys.readouterr().out


def test_run_checks_fails_when_a_season_is_missing(connection, capsys):
	connection.execute("DELETE FROM raw.games WHERE game_id = 0")
	assert run_checks(connection) is False
	assert "[FAIL] seasons in raw.games: 15" in capsys.readouterr().out
