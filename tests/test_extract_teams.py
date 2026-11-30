from unittest.mock import MagicMock, patch

import pytest

from src.extract.extract_teams import fetch_teams_for_season


def fake_standings(abbrevs):
	response = MagicMock()
	response.json.return_value = {
		"standings": [{"teamAbbrev": {"default": abbrev}} for abbrev in abbrevs]
	}
	return response


def test_fetch_teams_uses_march_first_of_end_year():
	with patch(
		"src.extract.extract_teams.requests.get", return_value=fake_standings(["SJS"])
	) as get:
		fetch_teams_for_season("20122013")
	assert get.call_args.args[0].endswith("/standings/2013-03-01")


def test_fetch_teams_returns_abbreviations():
	with patch(
		"src.extract.extract_teams.requests.get", return_value=fake_standings(["SJS", "ATL"])
	):
		assert fetch_teams_for_season("20102011") == ["SJS", "ATL"]


def test_fetch_teams_raises_when_standings_empty():
	with patch("src.extract.extract_teams.requests.get", return_value=fake_standings([])):
		with pytest.raises(ValueError):
			fetch_teams_for_season("20202021")
