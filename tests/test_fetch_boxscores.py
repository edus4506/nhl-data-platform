from unittest.mock import MagicMock, patch

import pytest
import requests

from src.extract.extract_boxscores import MAX_RETRIES, fetch_boxscores


def ok_response(data):
	response = MagicMock()
	response.json.return_value = data
	return response


def test_fetch_boxscores_retries_then_succeeds():
	side_effect = [requests.ConnectionError(), ok_response({"id": 1})]
	with patch("src.extract.extract_boxscores.requests.get", side_effect=side_effect) as get:
		with patch("src.extract.extract_boxscores.time.sleep") as sleep:
			assert fetch_boxscores(1) == {"id": 1}
	assert get.call_count == 2
	sleep.assert_called_once_with(5)


def test_fetch_boxscores_backoff_grows_with_attempt():
	side_effect = [requests.ConnectionError()] * 2 + [ok_response({"id": 1})]
	with patch("src.extract.extract_boxscores.requests.get", side_effect=side_effect):
		with patch("src.extract.extract_boxscores.time.sleep") as sleep:
			fetch_boxscores(1)
	assert [call.args[0] for call in sleep.call_args_list] == [5, 10]


def test_fetch_boxscores_raises_after_max_retries():
	with patch(
		"src.extract.extract_boxscores.requests.get", side_effect=requests.ConnectionError()
	) as get:
		with patch("src.extract.extract_boxscores.time.sleep"):
			with pytest.raises(requests.ConnectionError):
				fetch_boxscores(1)
	assert get.call_count == MAX_RETRIES
