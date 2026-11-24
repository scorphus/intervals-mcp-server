"""
Unit tests for the main MCP server tool functions in intervals_mcp_server.server.

These tests use monkeypatching to mock API responses and verify the formatting and output of each tool function:
- get_activities
- get_activity_details
- get_events
- get_event_by_id
- get_wellness_data
- get_activity_intervals
- download_workout_zwo

The tests ensure that the server's public API returns expected strings and handles data correctly.
"""

import asyncio
import os
import pathlib
import re
import sys
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("API_KEY", "test")
os.environ.setdefault("ATHLETE_ID", "i1")

from intervals_mcp_server.server import (  # pylint: disable=wrong-import-position
    add_or_update_event,
    calculate_date_info,
    calculate_swim_pace,
    download_workout_zwo,
    get_activities,
    get_activity_details,
    get_activity_hr_curve,
    get_activity_intervals,
    get_activity_pace_curve,
    get_activity_power_curves,
    get_activity_power_vs_hr,
    get_current_date_and_time_info,
    get_event_by_id,
    get_pace_curves,
    get_power_curves,
    get_power_hr_curve,
    get_wellness_data,
    list_events,
    set_activity_intervals,
)
from tests.sample_data import INTERVALS_DATA  # pylint: disable=wrong-import-position


def test_get_activities(monkeypatch):
    """
    Test get_activities returns a list of activity dictionaries.
    """
    sample = {
        "name": "Morning Ride",
        "id": 123,
        "type": "Ride",
        "startTime": "2024-01-01T08:00:00Z",
        "distance": 1000,
        "duration": 3600,
    }

    async def fake_request(*_args, **_kwargs):
        return [sample]

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activities(athlete_id="1", limit=1, include_unnamed=True))
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["name"] == "Morning Ride"
    assert result[0]["id"] == 123


def test_get_activity_details(monkeypatch):
    """
    Test get_activity_details returns a dictionary with activity details.
    """
    sample = {
        "name": "Morning Ride",
        "id": 123,
        "type": "Ride",
        "startTime": "2024-01-01T08:00:00Z",
        "distance": 1000,
        "duration": 3600,
    }

    async def fake_request(*_args, **_kwargs):
        return sample

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_details(123))
    assert isinstance(result, dict)
    assert result["name"] == "Morning Ride"
    assert result["id"] == 123


def test_get_activity_power_curves(monkeypatch):
    """
    Test get_activity_power_curves returns power curve data for a given activity.
    """
    sample_power_curves = [
        {"secs": 1, "watts": 1200},
        {"secs": 5, "watts": 800},
        {"secs": 10, "watts": 600},
        {"secs": 60, "watts": 400},
        {"secs": 300, "watts": 350},
        {"secs": 1200, "watts": 300},
    ]

    async def fake_request(*_args, **_kwargs):
        return sample_power_curves

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_power_curves("123"))
    assert isinstance(result, list)
    assert len(result) == 6
    assert result[0]["secs"] == 1
    assert result[0]["watts"] == 1200


def test_get_activity_power_curves_with_error(monkeypatch):
    """
    Test get_activity_power_curves handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "Activity not found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_activity_power_curves("123"))
    assert isinstance(result, str)
    assert "Error fetching activity power curve" in result
    assert "Activity not found" in result


def test_get_activity_power_curves_missing_id():
    """
    Test get_activity_power_curves returns error when activity_id is missing.
    """
    result = asyncio.run(get_activity_power_curves(""))
    assert result == "Error: Activity ID is required."

    result = asyncio.run(get_activity_power_curves(None))
    assert result == "Error: Activity ID is required."


def test_get_event_by_id(monkeypatch):
    """
    Test get_event_by_id returns a dictionary with event details.
    """
    event = {
        "id": "e1",
        "date": "2024-01-01",
        "name": "Test Event",
        "description": "desc",
        "race": True,
    }

    async def fake_request(*_args, **_kwargs):
        return event

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_event_by_id("e1", athlete_id="1"))
    assert isinstance(result, dict)
    assert result["id"] == "e1"
    assert result["name"] == "Test Event"


def test_get_wellness_data(monkeypatch):
    """
    Test get_wellness_data returns wellness data as dict or list.
    """
    wellness = {
        "2024-01-01": {
            "id": "2024-01-01",
            "ctl": 75,
            "sleepSecs": 28800,
        }
    }

    async def fake_request(*_args, **_kwargs):
        return wellness

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_wellness_data(athlete_id="1"))
    assert isinstance(result, dict)
    assert "2024-01-01" in result


def test_get_activity_intervals(monkeypatch):
    """
    Test get_activity_intervals returns a dictionary with interval data.
    """

    async def fake_request(*_args, **_kwargs):
        return INTERVALS_DATA

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_intervals("123"))
    assert isinstance(result, dict)
    assert "icu_intervals" in result or "icu_groups" in result


def _fake_intervals_api(monkeypatch, put_response=None):
    """Mock the API for set_activity_intervals and return the list of calls it receives."""
    calls = []

    async def fake_request(url, api_key=None, params=None, method="GET", data=None, **_kwargs):
        calls.append({"url": url, "method": method, "params": params, "data": data})
        if method == "GET":
            return {"id": "123", "type": "Ride"}
        return INTERVALS_DATA if put_response is None else put_response

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    return calls


def test_set_activity_intervals_replace_all(monkeypatch):
    """
    Test set_activity_intervals sends the intervals with all=true and returns the new intervals.
    """
    calls = _fake_intervals_api(monkeypatch)
    intervals = [
        {"start_index": 1139, "end_index": 1439, "type": "recovery"},
        {"start_index": 0, "end_index": 1139, "type": "Work", "label": "Rep 1", "average_watts": 250},
    ]
    result = asyncio.run(set_activity_intervals("123", intervals, replace_all=True))
    assert calls[-1] == {
        "url": "/activity/123/intervals",
        "method": "PUT",
        "params": {"all": True},
        "data": [
            {"start_index": 0, "end_index": 1139, "type": "WORK", "label": "Rep 1"},
            {"start_index": 1139, "end_index": 1439, "type": "RECOVERY"},
        ],
    }
    assert isinstance(result, dict)
    assert result["icu_intervals"][0]["label"] == "Rep 1"


def test_set_activity_intervals_merge_by_default(monkeypatch):
    """
    Test set_activity_intervals merges (all=false) unless replace_all is given.
    """
    calls = _fake_intervals_api(monkeypatch)
    asyncio.run(set_activity_intervals("123", [{"start_index": 60, "end_index": 120, "type": "WORK"}]))
    assert calls[-1]["method"] == "PUT"
    assert calls[-1]["params"] == {"all": False}
    assert calls[-1]["data"] == [{"start_index": 60, "end_index": 120, "type": "WORK"}]


def test_set_activity_intervals_rejects_bad_intervals(monkeypatch):
    """
    Test set_activity_intervals returns an error and sends nothing for invalid intervals.
    """
    calls = _fake_intervals_api(monkeypatch)
    cases = [
        ([], "No intervals given"),
        (["0-60"], "Interval 1 is not an object"),
        ([{"start_index": 0, "end_index": 60.5, "type": "WORK"}], "whole numbers"),
        ([{"start_index": "0", "end_index": 60, "type": "WORK"}], "whole numbers"),
        ([{"start_index": -1, "end_index": 60, "type": "WORK"}], "negative start_index"),
        ([{"start_index": 60, "end_index": 60, "type": "WORK"}], "must end after it starts"),
        ([{"start_index": 0, "end_index": 60, "type": "REST"}], "use WORK or RECOVERY"),
        ([{"start_index": 0, "end_index": 60}], "use WORK or RECOVERY"),
        ([{"start_index": 0, "end_index": 60, "type": "WORK", "label": 1}], "label that is not text"),
        (
            [
                {"start_index": 100, "end_index": 200, "type": "WORK"},
                {"start_index": 0, "end_index": 101, "type": "RECOVERY"},
            ],
            "Intervals 2 and 1 overlap",
        ),
    ]
    for intervals, message in cases:
        result = asyncio.run(set_activity_intervals("123", intervals))
        assert isinstance(result, str)
        assert result.startswith("Error")
        assert message in result
    assert not calls


def test_set_activity_intervals_with_error(monkeypatch):
    """
    Test set_activity_intervals returns the API error message.
    """
    _fake_intervals_api(monkeypatch, put_response={"error": True, "message": "422 Unprocessable Entity"})
    result = asyncio.run(
        set_activity_intervals("123", [{"start_index": 0, "end_index": 60, "type": "WORK"}])
    )
    assert result == "Error setting intervals: 422 Unprocessable Entity"


def test_add_or_update_event(monkeypatch):
    """
    Test add_or_update_event successfully posts an event and returns the response data.
    """
    expected_response = {
        "id": "e123",
        "start_date_local": "2024-01-15T00:00:00",
        "category": "WORKOUT",
        "name": "Test Workout",
        "type": "Ride",
    }

    _sample_data = {
        "steps": [
            {"duration": "15m", "target": "80%", "description": "Warm-up"},
            {"duration": "3m", "target": "110%", "description": "High-intensity interval"},
            {"duration": "3m", "target": "80%", "description": "Recovery"},
            {"duration": "10m", "target": "80%", "description": "Cool-down"},
        ]
    }

    async def fake_post_request(*_args, **_kwargs):
        return expected_response

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_post_request)
    result = asyncio.run(
        add_or_update_event(
            athlete_id="i1", start_date="2024-01-15", name="Test Workout", workout_type="Ride"
        )
    )
    assert "Successfully created event:" in result
    assert '"id": "e123"' in result
    assert '"name": "Test Workout"' in result


def test_get_current_date_and_time_info():  # pylint: disable=locally-disabled, too-many-statements
    """
    Test get_current_date_and_time_info returns current date and time information
    """
    result = asyncio.run(get_current_date_and_time_info())

    # Verify the structure
    assert isinstance(result, dict)
    assert "current_date" in result
    assert "current_time" in result
    assert "current_datetime" in result
    assert "current_datetime_with_tz" in result
    assert "timezone_name" in result
    assert "timezone_offset" in result
    assert "utc_datetime" in result
    assert "day_of_week" in result
    assert "week_number" in result
    assert "days_until_weekend" in result
    assert "is_weekend" in result
    assert "year" in result
    assert "month" in result
    assert "day" in result
    assert "hour" in result
    assert "minute" in result
    assert "second" in result

    # Verify data types and ranges
    assert isinstance(result["current_date"], str)
    assert isinstance(result["current_time"], str)
    assert isinstance(result["current_datetime"], str)
    assert isinstance(result["current_datetime_with_tz"], str)
    assert isinstance(result["timezone_name"], str)
    assert isinstance(result["timezone_offset"], str)
    assert isinstance(result["utc_datetime"], str)
    assert isinstance(result["day_of_week"], str)
    assert isinstance(result["week_number"], int)
    assert isinstance(result["days_until_weekend"], int)
    assert isinstance(result["is_weekend"], bool)
    assert isinstance(result["year"], int)
    assert isinstance(result["month"], int)
    assert isinstance(result["day"], int)
    assert isinstance(result["hour"], int)
    assert isinstance(result["minute"], int)
    assert isinstance(result["second"], int)

    # Verify reasonable ranges
    assert 0 <= result["days_until_weekend"] <= 6
    assert 1 <= result["month"] <= 12
    assert 1 <= result["day"] <= 31
    assert result["year"] >= 2025
    assert 0 <= result["hour"] <= 23
    assert 0 <= result["minute"] <= 59
    assert 0 <= result["second"] <= 59

    # Verify date and time formats
    datetime.strptime(result["current_date"], "%Y-%m-%d")  # Should not raise
    datetime.strptime(result["current_time"], "%H:%M:%S")  # Should not raise
    datetime.strptime(result["current_datetime"], "%Y-%m-%dT%H:%M:%S")  # Should not raise
    assert result["utc_datetime"].endswith("Z")  # UTC should end with Z

    # Verify timezone offset format (±HH:MM)
    assert re.match(r"^[+-]\d{2}:\d{2}$", result["timezone_offset"])

    # Verify timezone name is not empty
    assert len(result["timezone_name"]) > 0

    # Verify day of week is valid
    valid_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert result["day_of_week"] in valid_days


def test_calculate_date_info():
    """
    Test calculate_date_info returns correct information for given dates
    """
    # Test with today's date
    today = datetime.now().strftime("%Y-%m-%d")
    result = asyncio.run(calculate_date_info(today))

    assert isinstance(result, dict)
    assert result["date"] == today
    assert result["is_today"] is True
    assert result["is_past"] is False
    assert result["is_future"] is False
    assert result["days_from_today"] == 0

    # Test with future date
    future_date = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
    result = asyncio.run(calculate_date_info(future_date))

    assert result["date"] == future_date
    assert result["is_today"] is False
    assert result["is_past"] is False
    assert result["is_future"] is True
    assert result["days_from_today"] == 5

    # Test with past date
    past_date = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
    result = asyncio.run(calculate_date_info(past_date))

    assert result["date"] == past_date
    assert result["is_today"] is False
    assert result["is_past"] is True
    assert result["is_future"] is False
    assert result["days_from_today"] == -3

    # Test with known weekend date (Saturday June 7, 2025)
    result = asyncio.run(calculate_date_info("2025-06-07"))

    assert result["date"] == "2025-06-07"
    assert result["day_of_week"] == "Saturday"
    assert result["is_weekend"] is True
    assert result["year"] == 2025
    assert result["month"] == 6
    assert result["day"] == 7

    # Test with known weekday (Monday June 9, 2025)
    result = asyncio.run(calculate_date_info("2025-06-09"))

    assert result["date"] == "2025-06-09"
    assert result["day_of_week"] == "Monday"
    assert result["is_weekend"] is False


def test_calculate_date_info_invalid_format():
    """
    Test calculate_date_info handles invalid date formats gracefully
    """
    result = asyncio.run(calculate_date_info("invalid-date"))

    assert "error" in result
    assert result["error"] is True
    assert "Invalid date format" in result["message"]

    # Test other invalid formats
    result = asyncio.run(calculate_date_info("2025/06/09"))
    assert "error" in result
    assert result["error"] is True

    result = asyncio.run(calculate_date_info("June 9, 2025"))
    assert "error" in result
    assert result["error"] is True


def test_download_workout_zwo(monkeypatch):
    """
    Test download_workout_zwo returns a decoded ZWO file content when given a workout event.
    """
    # Sample ZWO file content (minimal valid XML)
    sample_zwo = """<?xml version="1.0" encoding="UTF-8"?>
<workout_file>
    <name>Test Workout</name>
    <sportType>bike</sportType>
</workout_file>"""

    # Mock API response - raw XML string (raw_response=True)
    async def fake_request(*_args, **_kwargs):
        return sample_zwo

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(download_workout_zwo(event_id="e123", athlete_id="1"))

    assert "<?xml version=" in result
    assert "Test Workout" in result
    assert "<workout_file>" in result
    assert "<sportType>bike</sportType>" in result


def test_download_workout_zwo_no_workout_file(monkeypatch):
    """
    Test download_workout_zwo returns an error when the event has no workout file.
    """
    # Mock API error response
    mock_response = {
        "error": True,
        "message": "No workout file found for this event",
    }

    async def fake_request(*_args, **_kwargs):
        return mock_response

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(download_workout_zwo(event_id="e123", athlete_id="1"))

    assert "Error downloading workout:" in result
    assert "No workout file found" in result


def test_list_events(monkeypatch):
    """
    Test list_events returns a list of event dictionaries.
    """
    sample_events = [
        {
            "id": "e1",
            "start_date_local": "2024-01-01T00:00:00",
            "category": "RACE_A",
            "name": "Big Race",
        },
        {
            "id": "e2",
            "start_date_local": "2024-01-15T00:00:00",
            "category": "WORKOUT",
            "name": "Interval Session",
        },
    ]

    async def fake_request(*_args, **_kwargs):
        return sample_events

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(list_events(athlete_id="1"))
    assert isinstance(result, list)
    assert len(result) == 2
    assert result[0]["id"] == "e1"
    assert result[1]["name"] == "Interval Session"


def test_list_events_with_error(monkeypatch):
    """
    Test list_events handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "Athlete not found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(list_events(athlete_id="1"))
    assert isinstance(result, str)
    assert "Error fetching events" in result


def test_get_power_curves(monkeypatch):
    """
    Test get_power_curves returns power curve data.
    """
    sample_curves = [
        {"secs": 5, "watts": 1200},
        {"secs": 60, "watts": 400},
        {"secs": 300, "watts": 350},
    ]

    async def fake_request(*_args, **_kwargs):
        return {"list": sample_curves}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_power_curves(athlete_id="1"))
    assert isinstance(result, list)
    assert len(result) == 3
    assert result[0]["watts"] == 1200


def test_get_power_curves_with_error(monkeypatch):
    """
    Test get_power_curves handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "No power data available"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_power_curves(athlete_id="1"))
    assert isinstance(result, str)
    assert "Error fetching power curves" in result


def test_get_pace_curves(monkeypatch):
    """
    Test get_pace_curves returns pace curve data.
    """
    sample_curves = [
        {"secs": 5, "pace": 180},
        {"secs": 60, "pace": 240},
        {"secs": 300, "pace": 260},
    ]

    async def fake_request(*_args, **_kwargs):
        return {"list": sample_curves}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_pace_curves(athlete_id="1"))
    assert isinstance(result, list)
    assert len(result) == 3
    assert result[0]["pace"] == 180


def test_get_pace_curves_with_error(monkeypatch):
    """
    Test get_pace_curves handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "No pace data available"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_pace_curves(athlete_id="1"))
    assert isinstance(result, str)
    assert "Error fetching pace curves" in result


def test_get_pace_curves_404_gives_friendly_message(monkeypatch):
    """
    Test get_pace_curves explains that pace curves only exist for pace-based
    sports instead of leaking a raw 404.
    """

    async def fake_request_404(*_args, **_kwargs):
        return {"error": True, "status_code": 404, "message": "404 Not Found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_404)
    result = asyncio.run(get_pace_curves(athlete_id="1", type_="Ride"))
    assert isinstance(result, str)
    assert "Ride" in result
    assert "Run and Swim" in result
    assert "404" not in result


# Realistic athlete curve payload: strings, lists, and nested dicts. The tools
# used to declare `list[dict[str, float]]`, which made FastMCP's output-schema
# validation reject every real response (regression guard for both curves tools).
ATHLETE_CURVES_PAYLOAD = [
    {
        "id": "42d",
        "label": "42 days",
        "start_date_local": "2026-08-06T00:00:00",
        "end_date_local": "2026-09-17T00:00:00",
        "secs": [1, 2, 5],
        "values": [944, 943, 929],
        "watts": [944, 943, 929],
        "watts_per_kg": [13.25, 13.24, 13.05],
        "activity_id": ["i179198857", "i179198857", "i183376223"],
        "powerModels": [{"type": "MORTON_3P", "ftp": 191}],
        "ranks": {},
        "mapPlot": {"startIndex": 71, "mapWatts": 260},
        "weight": 71.2,
    }
]


def test_get_power_curves_output_schema(monkeypatch):
    """
    Test get_power_curves passes FastMCP output-schema validation with a
    realistic payload when called through the MCP tool layer.
    """
    from intervals_mcp_server.server import mcp

    async def fake_request(*_args, **_kwargs):
        return {"list": ATHLETE_CURVES_PAYLOAD}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    asyncio.run(mcp.call_tool("get_power_curves", {"athlete_id": "i1"}))


def test_get_pace_curves_output_schema(monkeypatch):
    """
    Test get_pace_curves passes FastMCP output-schema validation with a
    realistic payload when called through the MCP tool layer.
    """
    from intervals_mcp_server.server import mcp

    async def fake_request(*_args, **_kwargs):
        return {"list": ATHLETE_CURVES_PAYLOAD}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    asyncio.run(mcp.call_tool("get_pace_curves", {"athlete_id": "i1"}))


def test_get_activity_pace_curve(monkeypatch):
    """
    Test get_activity_pace_curve returns pace curve data for a specific activity.
    """
    sample_curve = {
        "id": "i123",
        "secs": [1, 5, 10, 60, 300],
        "values": [180, 185, 190, 240, 260],
    }

    async def fake_request(*_args, **_kwargs):
        return sample_curve

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_pace_curve("i123"))
    assert isinstance(result, dict)
    assert result["id"] == "i123"
    assert len(result["secs"]) == 5


def test_get_activity_pace_curve_with_error(monkeypatch):
    """
    Test get_activity_pace_curve handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "Activity not found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_activity_pace_curve("i123"))
    assert isinstance(result, str)
    assert "Error fetching activity pace curve" in result


def test_get_activity_pace_curve_missing_id():
    """
    Test get_activity_pace_curve returns error when activity_id is missing.
    """
    result = asyncio.run(get_activity_pace_curve(""))
    assert result == "Error: Activity ID is required."


def test_get_power_hr_curve(monkeypatch):
    """
    Test get_power_hr_curve returns power vs HR curve data.
    """
    sample_curve = {
        "bucketSize": 10,
        "buckets": [
            {"watts": 100, "hr": 120, "secs": 3600},
            {"watts": 150, "hr": 140, "secs": 1800},
        ],
    }

    async def fake_request(*_args, **_kwargs):
        return sample_curve

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_power_hr_curve(athlete_id="1"))
    assert isinstance(result, dict)
    assert result["bucketSize"] == 10
    assert len(result["buckets"]) == 2


def test_get_power_hr_curve_with_error(monkeypatch):
    """
    Test get_power_hr_curve handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "No data available"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_power_hr_curve(athlete_id="1"))
    assert isinstance(result, str)
    assert "Error fetching power_hr curve" in result


def test_get_activity_power_vs_hr(monkeypatch):
    """
    Test get_activity_power_vs_hr returns power vs HR data for an activity.
    """
    sample_data = {
        "bucketSize": 10,
        "hrLag": 10,
        "powerHr": 2.5,
        "buckets": [{"watts": 200, "hr": 150}],
    }

    async def fake_request(*_args, **_kwargs):
        return sample_data

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_power_vs_hr("i123"))
    assert isinstance(result, dict)
    assert result["hrLag"] == 10
    assert result["powerHr"] == 2.5


def test_get_activity_power_vs_hr_with_error(monkeypatch):
    """
    Test get_activity_power_vs_hr handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "Activity not found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_activity_power_vs_hr("i123"))
    assert isinstance(result, str)
    assert "Error fetching activity power vs HR data" in result


def test_get_activity_power_vs_hr_missing_id():
    """
    Test get_activity_power_vs_hr returns error when activity_id is missing.
    """
    result = asyncio.run(get_activity_power_vs_hr(""))
    assert result == "Error: Activity ID is required."


def test_get_activity_hr_curve(monkeypatch):
    """
    Test get_activity_hr_curve returns HR curve data for an activity.
    """
    sample_curve = {
        "id": "i123",
        "secs": [1, 5, 10, 60, 300],
        "values": [150, 155, 160, 165, 170],
    }

    async def fake_request(*_args, **_kwargs):
        return sample_curve

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(get_activity_hr_curve("i123"))
    assert isinstance(result, dict)
    assert result["id"] == "i123"
    assert len(result["secs"]) == 5
    assert result["values"][0] == 150


def test_get_activity_hr_curve_with_error(monkeypatch):
    """
    Test get_activity_hr_curve handles API errors gracefully.
    """

    async def fake_request_error(*_args, **_kwargs):
        return {"error": True, "message": "Activity not found"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request_error)
    result = asyncio.run(get_activity_hr_curve("i123"))
    assert isinstance(result, str)
    assert "Error fetching activity HR curve" in result


def test_get_activity_hr_curve_missing_id():
    """
    Test get_activity_hr_curve returns error when activity_id is missing.
    """
    result = asyncio.run(get_activity_hr_curve(""))
    assert result == "Error: Activity ID is required."


def _fake_athlete_response(css_ms):
    return {
        "id": "i1",
        "sportSettings": [
            {"types": ["Swim", "OpenWaterSwim"], "threshold_pace": css_ms},
        ],
    }


def test_calculate_swim_pace_basic(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return _fake_athlete_response(1.25)

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=100, athlete_id="i1"))
    assert result["css_per_100m"] == "1:20"
    assert result["pace_per_25m"] == (20, 0)
    assert result["pace_per_25m_formatted"] == "20:00"
    assert result["pace_per_100m"] == "1:20"


def test_calculate_swim_pace_80_percent(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return _fake_athlete_response(1.25)

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=80, athlete_id="i1"))
    assert result["pace_per_25m"] == (25, 0)
    assert result["pace_per_25m_formatted"] == "25:00"
    assert result["pace_per_100m"] == "1:40"


def test_calculate_swim_pace_fractional(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return _fake_athlete_response(1.25)

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=70, athlete_id="i1"))
    assert result["pace_per_25m"] == (28, 57)
    assert result["pace_per_25m_formatted"] == "28:57"


def test_calculate_swim_pace_rounding_edge_case(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return _fake_athlete_response(0.94)

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=95, athlete_id="i1"))
    assert result["pace_per_25m"][1] < 100
    assert result["pace_per_25m"] == (28, 0)
    assert result["pace_per_25m_formatted"] == "28:00"


def test_calculate_swim_pace_mm_ss_truncation(monkeypatch):
    """CSS of ~0.9091 m/s → ~110s/100m = 1:50, not 1:49."""

    async def fake_request(*_args, **_kwargs):
        return _fake_athlete_response(0.9091)

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=100, athlete_id="i1"))
    assert result["css_per_100m"] == "1:50"
    assert result["pace_per_100m"] == "1:50"


def test_calculate_swim_pace_no_css(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return {"id": "i1", "sportSettings": []}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=80, athlete_id="i1"))
    assert isinstance(result, str)
    assert "No CSS" in result


def test_calculate_swim_pace_no_athlete_id():
    result = asyncio.run(calculate_swim_pace(percentage=80, athlete_id=""))
    assert isinstance(result, str)
    assert "No athlete ID" in result


def test_calculate_swim_pace_api_error(monkeypatch):
    async def fake_request(*_args, **_kwargs):
        return {"error": True, "message": "Unauthorized"}

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(calculate_swim_pace(percentage=80, athlete_id="i1"))
    assert isinstance(result, str)
    assert "Unauthorized" in result


def _run_middleware(method, path, body=b""):
    """Drive RefuseStreamsMiddleware with a raw ASGI request; return (status, body, app_called)."""
    from intervals_mcp_server.server import RefuseStreamsMiddleware

    called = {"app": False}

    async def inner_app(scope, receive, send):
        called["app"] = True
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"inner"})

    scope = {"type": "http", "method": method, "path": path, "headers": [], "client": ("1.2.3.4", 1)}
    sent = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(asyncio.wait_for(RefuseStreamsMiddleware(inner_app)(scope, receive, send), 2))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    out = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, out, called["app"]


def test_middleware_refuses_get_stream_immediately():
    status, _, app_called = _run_middleware("GET", "/mcp")
    assert status == 405
    assert not app_called


def test_middleware_refuses_subscriptions_listen_immediately():
    body = b'{"jsonrpc":"2.0","id":7,"method":"subscriptions/listen","params":{}}'
    status, out, app_called = _run_middleware("POST", "/mcp", body)
    assert status == 200
    assert not app_called
    import json as _json

    reply = _json.loads(out)
    assert reply["id"] == 7
    assert reply["error"]["code"] == -32601


def test_middleware_passes_normal_requests_through():
    body = b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
    status, out, app_called = _run_middleware("POST", "/mcp", body)
    assert app_called
    assert status == 200
    assert out == b"inner"


def test_get_activity_pace_curve_passes_output_validation(monkeypatch):
    """
    The pace-curve endpoint returns arrays, so the tool's declared output type
    must accept them; a too-narrow type made MCP reject every response.
    """
    from intervals_mcp_server.server import mcp

    curve = {
        "id": "i1",
        "distance": [25.0, 50.0, 100.0],
        "values": [18.2, 37.9, 80.4],
        "start_index": [10, 12, 15],
        "end_index": [28, 50, 95],
        "gap": False,
    }

    async def fake_request(*_args, **_kwargs):
        return curve

    monkeypatch.setattr("intervals_mcp_server.server.make_intervals_request", fake_request)
    result = asyncio.run(mcp.call_tool("get_activity_pace_curve", {"activity_id": "i1"}))
    assert not result.is_error
    assert result.structured_content["result"]["distance"] == [25.0, 50.0, 100.0]
