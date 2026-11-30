import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.extract.extract_schedule import fetch_team_schedule, save_raw_schedule


def test_fetch_team_schedule_uppercases_team():
	response = MagicMock()
	response.json.return_value = {"games": []}
	with patch("src.extract.extract_schedule.requests.get", return_value=response) as get:
		fetch_team_schedule("sjs", "20232024")
	assert get.call_args.args[0].endswith("/club-schedule-season/SJS/20232024")


def test_save_raw_schedule_path_is_correct(tmp_path, monkeypatch):
	monkeypatch.chdir(tmp_path)
	path = save_raw_schedule({"games": []}, "sjs", "20232024")
	assert path == Path("data") / "raw" / "season=20232024" / "team=SJS" / "schedule.json"


def test_save_raw_schedule_content_is_correct(tmp_path, monkeypatch):
	monkeypatch.chdir(tmp_path)
	data = {"games": [{"id": 2023020001}]}
	path = save_raw_schedule(data, "SJS", "20232024")
	assert json.loads(path.read_text()) == data
