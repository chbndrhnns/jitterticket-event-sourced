from fastapi.testclient import TestClient

from jitterticket.bootstrap import DEFAULT_CUSTOMER_ID
from jitterticket.main import create_app
from jitterticket.settings import Settings


def test_health_route() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_customers_api_lists_seeded_customer() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))

    response = client.get("/api/customers")

    assert response.status_code == 200
    assert response.json() == [
        {
            "customerId": str(DEFAULT_CUSTOMER_ID.id),
            "customerName": "First Customer",
        }
    ]


def test_schedule_get_and_purchase_ticket_flow() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))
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

    concert = client.get(f"/api/concerts/{concert_id}")
    concert_list = client.get("/api/concerts")
    purchase = client.post(
        f"/api/concerts/{concert_id}/tickets",
        json={"customerId": str(DEFAULT_CUSTOMER_ID.id), "quantity": 4},
    )
    concert_after_purchase = client.get(f"/api/concerts/{concert_id}")
    sales = client.get("/api/concert-sales")

    assert created.status_code == 201
    assert concert.status_code == 200
    assert concert.json()["artist"] == "Headliner"
    assert concert.json()["availableTicketCount"] == 100
    assert concert_list.status_code == 200
    assert concert_list.json() == [
        {
            "concertId": concert_id,
            "artist": "Headliner",
            "ticketPrice": 35,
            "showDateTime": "2025-11-11T20:00:00",
            "doorsTime": "19:00:00",
        }
    ]
    assert purchase.status_code == 200
    assert purchase.json()["ticketOrderId"]
    assert concert_after_purchase.json()["availableTicketCount"] == 96
    assert sales.status_code == 200
    assert sales.json() == [
        {
            "concertId": concert_id,
            "artist": "Headliner",
            "showDateTime": "2025-11-11T20:00:00",
            "totalQuantity": 4,
            "totalSales": 140,
        }
    ]


def test_schedule_conflict_returns_409() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))
    payload = {
        "artist": "Headliner",
        "ticketPrice": 35,
        "showDateTime": "2025-11-11T20:00:00",
        "doorsTime": "19:00:00",
        "capacity": 100,
        "maxTicketsPerPurchase": 4,
    }

    first = client.post("/api/concerts", json=payload)
    second = client.post("/api/concerts", json=payload | {"artist": "Conflict"})

    assert first.status_code == 201
    assert second.status_code == 409
    assert "2025-11-11" in second.json()["detail"]


def test_schedule_rejects_invalid_doors_time_with_400() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))

    response = client.post(
        "/api/concerts",
        json={
            "artist": "Headliner",
            "ticketPrice": 35,
            "showDateTime": "2025-11-11T20:00:00",
            "doorsTime": "19:31:00",
            "capacity": 100,
            "maxTicketsPerPurchase": 4,
        },
    )

    assert response.status_code == 400
    assert "Doors Time" in response.json()["detail"]


def test_reschedule_missing_concert_returns_404() -> None:
    client = TestClient(create_app(Settings(event_store_type="memory")))

    response = client.post(
        "/api/concerts/10000000-0000-0000-0000-000000000001/reschedule",
        json={"showDateTime": "2025-11-12T20:00:00", "doorsTime": "19:00:00"},
    )

    assert response.status_code == 404
