from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

LONDON = ZoneInfo("Europe/London")


def ts(*args):
    return int(datetime(*args, tzinfo=LONDON).timestamp())


def test_pages_render(client):
    for path in ["/", "/history", "/history/edit"]:
        assert client.get(path).status_code == 200


def test_add_and_list_today(client, add_score):
    score_id = add_score(notes="  great rally  ")
    scores = client.get("/api/scores").get_json()
    assert [s["id"] for s in scores] == [score_id]
    assert scores[0]["notes"] == "great rally"


@pytest.mark.parametrize("overrides, message", [
    ({"curtain_players": ""}, "Players are required"),
    ({"door_players": None}, "Players are required"),
    ({"door_players": "JP/SU"}, "both sides"),
    ({"curtain_score": -1}, "negative"),
    ({"curtain_score": "21"}, "whole numbers"),
    ({"curtain_score": True}, "whole numbers"),
    ({"door_score": None}, "whole numbers"),
    ({"door_score": 21}, "tied"),
    ({"notes": 5}, "Notes"),
    ({"timestamp": "yesterday"}, "Timestamp"),
])
def test_add_rejects_invalid(client, overrides, message):
    payload = {"curtain_players": "JP/JH", "door_players": "DJ/JS",
               "curtain_score": 21, "door_score": 15, **overrides}
    response = client.post("/api/scores", json=payload)
    assert response.status_code == 400
    assert message in response.get_json()["error"]


def test_add_rejects_non_json(client):
    response = client.post("/api/scores", data="nope")
    assert response.status_code == 400


def test_scores_above_30_allowed(client, add_score):
    add_score(curtain_score=32, door_score=30)


def test_ordered_by_match_time_not_entry_order(client, add_score):
    newer = add_score(timestamp=ts(2026, 3, 2, 19))
    older = add_score(timestamp=ts(2026, 3, 1, 19))  # backfilled later
    scores = client.get("/api/scores?all=true").get_json()
    assert [s["id"] for s in scores] == [newer, older]


def test_date_filter_uses_uk_time_in_summer(client, add_score):
    # 00:30 BST on 1 July is 23:30 UTC on 30 June
    late = add_score(timestamp=ts(2026, 7, 1, 0, 30))
    assert [s["id"] for s in client.get("/api/scores?date=2026-07-01").get_json()] == [late]
    assert client.get("/api/scores?date=2026-06-30").get_json() == []


def test_date_filter_bad_input(client):
    assert client.get("/api/scores?date=01/07/2026").status_code == 400
    assert client.get("/api/scores?date=2026-07-01&all=true").status_code == 400
    assert client.get("/api/scores?all=maybe").status_code == 400


def test_all_false_with_timestamps_is_allowed(client, add_score):
    score_id = add_score(timestamp=100)
    response = client.get("/api/scores?all=false&start_timestamp=0&end_timestamp=200")
    assert response.status_code == 200
    assert [s["id"] for s in response.get_json()] == [score_id]


def test_update_score(client, add_score):
    score_id = add_score()
    payload = {"timestamp": ts(2026, 1, 5, 20), "curtain_players": "JP/SU",
               "door_players": "DJ/JH", "curtain_score": 18, "door_score": 21, "notes": ""}
    assert client.put(f"/api/scores/{score_id}", json=payload).status_code == 200
    [score] = client.get("/api/scores?date=2026-01-05").get_json()
    assert score["curtain_players"] == "JP/SU"
    assert score["door_score"] == 21
    assert score["notes"] is None


def test_update_requires_timestamp(client, add_score):
    score_id = add_score()
    payload = {"curtain_players": "JP", "door_players": "DJ", "curtain_score": 21, "door_score": 10}
    assert client.put(f"/api/scores/{score_id}", json=payload).status_code == 400


def test_update_missing_score(client):
    payload = {"timestamp": 1, "curtain_players": "JP", "door_players": "DJ",
               "curtain_score": 21, "door_score": 10}
    assert client.put("/api/scores/999", json=payload).status_code == 404


def test_delete_score(client, add_score):
    score_id = add_score()
    assert client.delete(f"/api/scores/{score_id}").status_code == 200
    assert client.get("/api/scores?all=true").get_json() == []
    assert client.delete(f"/api/scores/{score_id}").status_code == 404
