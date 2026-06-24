from datetime import datetime, time
from uuid import UUID

from jitterticket.adapters.in_web.views import EventView
from jitterticket.domain.events import ConcertRescheduled
from jitterticket.domain.ids import ConcertId


def test_event_view_uses_event_type_name_and_event_specific_fields() -> None:
    event = ConcertRescheduled(
        concert_id=ConcertId(UUID("10000000-0000-0000-0000-000000000001")),
        new_show_datetime=datetime(2025, 11, 12, 20, 0),
        new_doors_time=time(19, 0),
        event_sequence=5,
    )

    event_view = EventView.of(event)

    assert event_view.event_name == "ConcertRescheduled"
    assert event_view.event_sequence == 5
    assert {field.name: field.value for field in event_view.fields} == {
        "newShowDateTime": "2025-11-12T20:00",
        "newDoorsTime": "19:00",
    }
