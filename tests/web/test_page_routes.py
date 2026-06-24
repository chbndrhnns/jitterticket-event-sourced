from datetime import date, datetime

from fastapi.testclient import TestClient

from jitterticket.adapters.in_web.routes import _long_date
from jitterticket.bootstrap import DEFAULT_CUSTOMER_ID
from jitterticket.main import create_app
from jitterticket.settings import Settings


def _client() -> TestClient:
    return TestClient(create_app(Settings(event_store_type="memory")))


def _scheduled_concert_id(client: TestClient) -> str:
    response = client.post(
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

    assert response.status_code == 201
    return str(response.json()["concertId"])


def test_concerts_page_lists_on_sale_concerts() -> None:
    client = _client()
    _scheduled_concert_id(client)

    response = client.get("/concerts")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "On-Sale Events" in response.text
    assert "Headliner" in response.text
    assert "Buy Tickets" in response.text


def test_home_page_links_to_primary_views() -> None:
    client = _client()

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "JitterTicket Concert Ticketing" in response.text
    assert "/concerts" in response.text
    assert "/event-viewer" in response.text
    assert "/concert-sales" in response.text


def test_legacy_concert_image_is_served() -> None:
    client = _client()

    response = client.get("/concert-with-lights.jpeg")

    assert response.status_code == 200
    assert "image/jpeg" in response.headers["content-type"]
    assert response.content.startswith(b"\xff\xd8")


def test_schedule_page_renders_form_with_stable_field_names() -> None:
    client = _client()

    response = client.get("/schedule")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'name="artist"' in response.text
    assert 'name="ticketPrice"' in response.text
    assert 'name="maxCapacity"' in response.text
    assert 'name="maxPerPurchase"' in response.text
    assert 'name="showDate"' in response.text
    assert 'name="showTime"' in response.text
    assert 'name="doorsTime"' in response.text


def test_purchase_page_renders_ticket_order_form() -> None:
    client = _client()
    concert_id = _scheduled_concert_id(client)

    response = client.get(f"/concerts/{concert_id}")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Purchase Tickets" in response.text
    assert "Headliner" in response.text
    assert 'name="customerId"' in response.text
    assert 'name="quantity"' in response.text
    assert str(DEFAULT_CUSTOMER_ID.id) in response.text


def test_base_stylesheet_is_served_at_legacy_path() -> None:
    client = _client()

    response = client.get("/site.css")

    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]
    assert ".numeric-column" in response.text


def test_concert_sales_page_renders_projection_totals() -> None:
    client = _client()
    concert_id = _scheduled_concert_id(client)
    purchase = client.post(
        f"/api/concerts/{concert_id}/tickets",
        json={"customerId": str(DEFAULT_CUSTOMER_ID.id), "quantity": 4},
    )

    response = client.get("/concert-sales")

    assert purchase.status_code == 200
    assert response.status_code == 200
    assert "Concert Sales Report" in response.text
    assert "Headliner" in response.text
    assert "4" in response.text
    assert "140" in response.text


def test_long_date_formats_datetime_date_and_iso_string() -> None:
    assert _long_date(datetime(2025, 11, 11, 20, 0)) == "November 11, 2025"
    assert _long_date(date(2025, 11, 11)) == "November 11, 2025"
    assert _long_date("2025-11-11T20:00:00") == "November 11, 2025"


def test_schedule_form_posts_and_redirects_to_concerts() -> None:
    client = _client()

    response = client.post(
        "/schedule",
        data={
            "artist": "Form Headliner",
            "ticketPrice": "45",
            "showDate": "2026-04-10",
            "showTime": "20:00",
            "doorsTime": "19:00",
            "maxCapacity": "100",
            "maxPerPurchase": "4",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/concerts"
    concerts = client.get("/concerts")
    assert "Form Headliner" in concerts.text


def test_schedule_form_invalid_doors_time_rerenders_with_error_and_form_data() -> None:
    client = _client()

    response = client.post(
        "/schedule",
        data={
            "artist": "Form Headliner",
            "ticketPrice": "45",
            "showDate": "2026-04-10",
            "showTime": "20:00",
            "doorsTime": "19:31",
            "maxCapacity": "100",
            "maxPerPurchase": "4",
        },
    )

    assert response.status_code == 400
    assert "Doors Time" in response.text
    assert 'value="Form Headliner"' in response.text
    assert 'value="19:31"' in response.text


def test_purchase_form_redirects_to_confirmation_page() -> None:
    client = _client()
    concert_id = _scheduled_concert_id(client)

    response = client.post(
        f"/concerts/{concert_id}",
        data={"customerId": str(DEFAULT_CUSTOMER_ID.id), "quantity": "2"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].startswith(
        f"/customers/{DEFAULT_CUSTOMER_ID.id}/confirmations/"
    )
    confirmation = client.get(response.headers["location"])
    assert confirmation.status_code == 200
    assert "Enjoy the Show" in confirmation.text
    assert "Headliner" in confirmation.text


def test_reschedule_page_renders_form_and_post_updates_concert() -> None:
    client = _client()
    concert_id = _scheduled_concert_id(client)

    page = client.get(f"/reschedule/{concert_id}")
    response = client.post(
        f"/reschedule/{concert_id}",
        data={
            "newShowDate": "2025-11-12",
            "newShowTime": "20:30",
            "newDoorsTime": "19:30",
        },
        follow_redirects=False,
    )
    concert = client.get(f"/api/concerts/{concert_id}")

    assert page.status_code == 200
    assert "Reschedule Concert" in page.text
    assert 'name="newShowDate"' in page.text
    assert 'name="newShowTime"' in page.text
    assert 'name="newDoorsTime"' in page.text
    assert 'value="2025-11-11"' in page.text
    assert 'value="20:00"' in page.text
    assert 'value="19:00"' in page.text
    assert response.status_code == 303
    assert response.headers["location"] == f"/reschedule/{concert_id}"
    assert concert.json()["showDateTime"] == "2025-11-12T20:30:00"
