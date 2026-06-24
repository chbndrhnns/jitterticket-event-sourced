import pytest
from fastapi.testclient import TestClient

from jitterticket.bootstrap import DEFAULT_CUSTOMER_ID
from jitterticket.main import create_app
from jitterticket.settings import Settings


def test_event_viewer_api_lists_projection_choices() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))

    response = client.get("/api/event-viewer")

    assert response.status_code == 200
    assert response.json() == [
        {"aggregateName": "Concert", "urlPath": "/event-viewer/concerts"},
        {"aggregateName": "Customer", "urlPath": "/event-viewer/customers"},
    ]


def test_event_viewer_api_shows_concert_events_and_selected_projection_state() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))
    concert_id = _create_concert_with_three_events(client)

    default_response = client.get(f"/api/event-viewer/concerts/{concert_id}")
    selected_response = client.get(f"/api/event-viewer/concerts/{concert_id}?selectedEvent=1")

    assert default_response.status_code == 200
    default_payload = default_response.json()
    assert default_payload["selectedEvent"] == 3
    assert [event["eventName"] for event in default_payload["events"]] == [
        "TicketsSold",
        "ConcertRescheduled",
        "ConcertScheduled",
    ]
    assert default_payload["projectedState"] == [
        "Artist: Headliner",
        "Show Time: 2025-12-12T20:00",
        "Doors Time: 19:30",
        "Tickets Remaining: 96",
    ]

    assert selected_response.status_code == 200
    assert selected_response.json()["selectedEvent"] == 1
    assert selected_response.json()["projectedState"] == [
        "Artist: Headliner",
        "Show Time: 2025-11-11T20:00",
        "Doors Time: 19:00",
        "Tickets Remaining: 100",
    ]


@pytest.mark.parametrize("selected_event", [-999, 3, 999])
def test_event_viewer_api_clamps_out_of_range_selected_event_to_most_recent(
    selected_event: int,
) -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))
    concert_id = _create_concert_with_three_events(client)

    response = client.get(f"/api/event-viewer/concerts/{concert_id}?selectedEvent={selected_event}")

    assert response.status_code == 200
    assert response.json()["selectedEvent"] == 3
    assert len(response.json()["events"]) == 3


def test_event_viewer_pages_render_projection_aggregate_and_event_views() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))
    concert_id = _create_concert_with_three_events(client)

    choices = client.get("/event-viewer")
    aggregates = client.get("/event-viewer/concerts")
    events = client.get(f"/event-viewer/concerts/{concert_id}?selectedEvent=1")

    assert choices.status_code == 200
    assert "Choose a Projection" in choices.text
    assert aggregates.status_code == 200
    assert concert_id in aggregates.text
    assert events.status_code == 200
    assert "ConcertRescheduled" in events.text
    assert "After event #1" in events.text


def _create_concert_with_three_events(client: TestClient) -> str:
    created = client.post(
        "/api/concerts",
        json={
            "artist": "Headliner",
            "ticketPrice": 35,
            "showDateTime": "2025-11-11T20:00:00",
            "doorsTime": "19:00:00",
            "capacity": 100,
            "maxTicketsPerPurchase": 4,
        },
    )
    concert_id = created.json()["concertId"]
    client.post(
        f"/api/concerts/{concert_id}/reschedule",
        json={"showDateTime": "2025-12-12T20:00:00", "doorsTime": "19:30:00"},
    )
    client.post(
        f"/api/concerts/{concert_id}/tickets",
        json={"customerId": str(DEFAULT_CUSTOMER_ID.id), "quantity": 4},
    )
    return str(concert_id)
