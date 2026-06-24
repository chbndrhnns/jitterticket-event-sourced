from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from jitterticket.adapters.in_web.schemas import (
    AggregateSummaryResponse,
    AvailableConcertResponse,
    ConcertResponse,
    ConcertSalesSummaryResponse,
    CreatedConcertResponse,
    EventFieldResponse,
    EventViewerAggregateResponse,
    EventViewerEventsResponse,
    EventViewResponse,
    ProjectionChoiceResponse,
    PurchaseTicketsRequest,
    RegisteredCustomerResponse,
    RescheduleConcertRequest,
    ScheduleConcertRequest,
    TicketOrderResponse,
)
from jitterticket.adapters.in_web.views import (
    AggregateEventsView,
    ProjectionChoice,
    ProjectionChoices,
    aggregate_events_view,
    create_projection_choices,
)
from jitterticket.application.commands import (
    ConcertNotFoundError,
    InvalidParamsError,
    RescheduleParams,
    ScheduleParams,
    SchedulingConflictError,
)
from jitterticket.application.use_cases import CustomerNotFoundError
from jitterticket.bootstrap import ApplicationContainer
from jitterticket.domain.concert import Concert
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId

router = APIRouter()
_PACKAGE_DIR = Path(__file__).parent
_TEMPLATE_DIR = _PACKAGE_DIR / "templates"
_STATIC_DIR = _PACKAGE_DIR / "static"
templates = Jinja2Templates(directory=str(_TEMPLATE_DIR))


def container_from(request: Request) -> ApplicationContainer:
    return cast(ApplicationContainer, request.app.state.container)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/site.css")
def site_css() -> FileResponse:
    return FileResponse(_STATIC_DIR / "site.css", media_type="text/css")


@router.get("/")
def home_page(request: Request) -> object:
    return templates.TemplateResponse(request, "index.html")


@router.get("/concert-with-lights.jpeg")
def concert_with_lights() -> FileResponse:
    return FileResponse(_STATIC_DIR / "concert-with-lights.jpeg", media_type="image/jpeg")


@router.get("/concerts")
def concerts_page(request: Request) -> object:
    container = container_from(request)
    concerts = [
        {
            "concertId": concert.concert_id.id,
            "artist": concert.artist,
            "showDate": concert.show_datetime.date().isoformat(),
            "showTime": concert.show_datetime.time().strftime("%H:%M"),
            "ticketPrice": concert.ticket_price,
        }
        for concert in container.available_concerts_projection.projection.available_concerts
    ]
    return templates.TemplateResponse(
        request,
        "concerts.html",
        {"concerts": concerts},
    )


@router.get("/schedule")
def schedule_page(request: Request) -> object:
    return templates.TemplateResponse(
        request,
        "schedule-concert.html",
        {
            "scheduleForm": {
                "artist": "",
                "ticketPrice": 25,
                "showDate": "",
                "showTime": "20:00",
                "doorsTime": "19:00",
                "maxCapacity": 100,
                "maxPerPurchase": 8,
            },
            "errorMessage": "",
        },
    )


@router.post("/schedule")
def schedule_concert_form(
    request: Request,
    artist: Annotated[str, Form()],
    ticket_price: Annotated[int, Form(alias="ticketPrice")],
    show_date: Annotated[str, Form(alias="showDate")],
    show_time: Annotated[str, Form(alias="showTime")],
    doors_time: Annotated[str, Form(alias="doorsTime")],
    max_capacity: Annotated[int, Form(alias="maxCapacity")],
    max_per_purchase: Annotated[int, Form(alias="maxPerPurchase")],
) -> object:
    container = container_from(request)
    schedule_form = {
        "artist": artist,
        "ticketPrice": ticket_price,
        "showDate": show_date,
        "showTime": show_time,
        "doorsTime": doors_time,
        "maxCapacity": max_capacity,
        "maxPerPurchase": max_per_purchase,
    }
    try:
        container.commands.create_schedule_command()(
            ScheduleParams(
                artist,
                ticket_price,
                datetime.fromisoformat(f"{show_date}T{show_time}"),
                datetime.strptime(doors_time, "%H:%M").time(),
                max_capacity,
                max_per_purchase,
            )
        )
    except SchedulingConflictError as exc:
        return templates.TemplateResponse(
            request,
            "schedule-concert.html",
            {"scheduleForm": schedule_form, "errorMessage": str(exc)},
            status_code=status.HTTP_409_CONFLICT,
        )
    except InvalidParamsError as exc:
        return templates.TemplateResponse(
            request,
            "schedule-concert.html",
            {"scheduleForm": schedule_form, "errorMessage": str(exc)},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return RedirectResponse("/concerts", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/concerts/{concert_id}")
def purchase_page(concert_id: str, request: Request) -> object:
    container = container_from(request)
    concert = container.concert_store.find_by_id(ConcertId.from_str(concert_id))
    if concert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return templates.TemplateResponse(
        request,
        "purchase-tickets.html",
        {
            "concert": {
                "concertId": concert.id.id if concert.id is not None else concert_id,
                "artist": concert.artist,
                "showDate": concert.show_datetime.date().isoformat(),
                "showTime": concert.show_datetime.time().strftime("%H:%M"),
                "ticketPrice": concert.ticket_price,
            },
            "ticketOrderForm": {
                "customerId": "68f5b2c2-d70d-4992-ad78-c94809ae9a6a",
                "quantity": 2,
            },
        },
    )


@router.get("/reschedule/{concert_id}")
def reschedule_page(concert_id: str, request: Request) -> object:
    container = container_from(request)
    concert = container.concert_store.find_by_id(ConcertId.from_str(concert_id))
    if concert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return templates.TemplateResponse(
        request,
        "reschedule-concert.html",
        _reschedule_context(request, concert, ""),
    )


@router.post("/reschedule/{concert_id}")
def reschedule_concert_form(
    concert_id: str,
    new_show_date: Annotated[str, Form(alias="newShowDate")],
    new_show_time: Annotated[str, Form(alias="newShowTime")],
    new_doors_time: Annotated[str, Form(alias="newDoorsTime")],
    request: Request,
) -> object:
    container = container_from(request)
    concert = container.concert_store.find_by_id(ConcertId.from_str(concert_id))
    if concert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    try:
        container.commands.create_reschedule_command()(
            ConcertId.from_str(concert_id),
            RescheduleParams(
                datetime.fromisoformat(f"{new_show_date}T{new_show_time}"),
                datetime.strptime(new_doors_time, "%H:%M").time(),
            ),
        )
    except SchedulingConflictError as exc:
        return templates.TemplateResponse(
            request,
            "reschedule-concert.html",
            _reschedule_context(
                request,
                concert,
                str(exc),
                new_show_date,
                new_show_time,
                new_doors_time,
            ),
            status_code=status.HTTP_409_CONFLICT,
        )
    except ConcertNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return RedirectResponse(f"/reschedule/{concert_id}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/concerts/{concert_id}")
def purchase_tickets_form(
    concert_id: str,
    customer_id: Annotated[str, Form(alias="customerId")],
    quantity: Annotated[int, Form()],
    request: Request,
) -> RedirectResponse:
    container = container_from(request)
    ticket_order_id = container.purchase_tickets_use_case.purchase_tickets(
        ConcertId.from_str(concert_id),
        CustomerId.from_str(customer_id),
        quantity,
    )
    if ticket_order_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return RedirectResponse(
        f"/customers/{customer_id}/confirmations/{ticket_order_id.id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/customers/{customer_id}/confirmations/{ticket_order_id}")
def purchase_confirmation(customer_id: str, ticket_order_id: str, request: Request) -> object:
    container = container_from(request)
    customer = container.customer_store.find_by_id(CustomerId.from_str(customer_id))
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    ticket_order = customer.ticket_order_for(TicketOrderId(UUID(ticket_order_id)))
    if ticket_order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket order not found")
    concert = container.concert_store.find_by_id(ticket_order.concert_id)
    if concert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return templates.TemplateResponse(
        request,
        "purchase-confirmation.html",
        {
            "numberOfTickets": ticket_order.quantity,
            "artist": concert.artist,
            "showDateTime": concert.show_datetime.strftime("%B %-d, %Y %-I:%M %p"),
        },
    )


@router.get("/concert-sales")
def concert_sales_page(request: Request) -> object:
    container = container_from(request)
    return templates.TemplateResponse(
        request,
        "concert-sales-view.html",
        {
            "salesSummaryViews": [
                {
                    "concertId": summary.concert_id.id,
                    "artist": summary.artist,
                    "showDate": _long_date(summary.show_datetime),
                    "ticketsSold": summary.total_quantity,
                    "totalSales": summary.total_sales,
                }
                for summary in container.concert_sales_projection.all_sales_summaries()
            ]
        },
    )


@router.get("/event-viewer")
def event_viewer_page(request: Request) -> object:
    container = container_from(request)
    choices = _projection_choices_for(container)
    return templates.TemplateResponse(
        request,
        "event-viewer/projection-choices.html",
        {"projections": [choice.summary() for choice in choices.choices()]},
    )


@router.get("/event-viewer/{aggregate_name}")
def event_viewer_aggregates_page(aggregate_name: str, request: Request) -> object:
    choice = _projection_choice_for(container_from(request), aggregate_name)
    return templates.TemplateResponse(
        request,
        "event-viewer/list-aggregates.html",
        {
            "aggregateName": choice.aggregate_name,
            "urlPath": choice.url_path,
            "aggregates": choice.aggregate_summary_views(),
        },
    )


@router.get("/event-viewer/{aggregate_name}/{uuid_string}")
def event_viewer_events_page(
    aggregate_name: str,
    uuid_string: str,
    request: Request,
    selected_event: Annotated[int, Query(alias="selectedEvent")] = -1,
) -> object:
    choice = _projection_choice_for(container_from(request), aggregate_name)
    try:
        uuid = UUID(uuid_string)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Aggregate not found"
        ) from exc
    view = aggregate_events_view(choice, uuid, selected_event)
    if view is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aggregate not found")
    return templates.TemplateResponse(
        request,
        "event-viewer/view-events.html",
        {
            "uuid": view.uuid,
            "selectedEvent": view.selected_event,
            "events": view.events,
            "aggregateName": view.aggregate_name,
            "urlPath": view.url_path,
            "projectedState": view.projected_state,
        },
    )


def _reschedule_context(
    request: Request,
    concert: Concert,
    error_message: str,
    new_show_date: str | None = None,
    new_show_time: str | None = None,
    new_doors_time: str | None = None,
) -> dict[str, object]:
    if concert.id is None:
        msg = "Reschedule page requires a concert ID."
        raise RuntimeError(msg)
    return {
        "request": request,
        "concert": {
            "concertId": concert.id.id,
            "artist": concert.artist,
            "showDate": concert.show_datetime.date().isoformat(),
            "showTime": concert.show_datetime.time().strftime("%H:%M"),
        },
        "rescheduleForm": {
            "newShowDate": new_show_date or concert.show_datetime.date().isoformat(),
            "newShowTime": new_show_time or concert.show_datetime.time().strftime("%H:%M"),
            "newDoorsTime": new_doors_time or concert.doors_time.strftime("%H:%M"),
        },
        "errorMessage": error_message,
    }


@router.post(
    "/api/concerts",
    response_model=CreatedConcertResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
def schedule_concert(payload: ScheduleConcertRequest, request: Request) -> CreatedConcertResponse:
    container = container_from(request)
    try:
        concert_id = container.commands.create_schedule_command()(
            ScheduleParams(
                payload.artist,
                payload.ticket_price,
                payload.show_datetime,
                payload.doors_time,
                payload.capacity,
                payload.max_tickets_per_purchase,
            )
        )
    except SchedulingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except InvalidParamsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return CreatedConcertResponse(concert_id=concert_id.id)


@router.get(
    "/api/concerts",
    response_model=list[AvailableConcertResponse],
    response_model_by_alias=True,
)
def list_concerts(request: Request) -> list[AvailableConcertResponse]:
    container = container_from(request)
    return [
        AvailableConcertResponse(
            concert_id=concert.concert_id.id,
            artist=concert.artist,
            ticket_price=concert.ticket_price,
            show_datetime=concert.show_datetime,
            doors_time=concert.doors_time,
        )
        for concert in container.available_concerts_projection.projection.available_concerts
    ]


@router.get(
    "/api/concert-sales",
    response_model=list[ConcertSalesSummaryResponse],
    response_model_by_alias=True,
)
def concert_sales(request: Request) -> list[ConcertSalesSummaryResponse]:
    container = container_from(request)
    return [
        ConcertSalesSummaryResponse(
            concert_id=summary.concert_id.id,
            artist=summary.artist,
            show_datetime=summary.show_datetime,
            total_quantity=summary.total_quantity,
            total_sales=summary.total_sales,
        )
        for summary in container.concert_sales_projection.all_sales_summaries()
    ]


@router.get(
    "/api/customers",
    response_model=list[RegisteredCustomerResponse],
    response_model_by_alias=True,
)
def customers(request: Request) -> list[RegisteredCustomerResponse]:
    container = container_from(request)
    return [
        RegisteredCustomerResponse(
            customer_id=customer.customer_id.id,
            customer_name=customer.customer_name,
        )
        for customer in container.registered_customers_projection.projection.registered_customers
    ]


@router.get("/api/event-viewer", response_model=list[ProjectionChoiceResponse])
def event_viewer_choices(request: Request) -> list[ProjectionChoiceResponse]:
    choices = _projection_choices_for(container_from(request))
    return [
        ProjectionChoiceResponse(
            aggregate_name=choice.aggregate_name,
            url_path=choice.url_path,
        )
        for choice in choices.choices()
    ]


@router.get("/api/event-viewer/{aggregate_name}", response_model=EventViewerAggregateResponse)
def event_viewer_aggregates(
    aggregate_name: str,
    request: Request,
) -> EventViewerAggregateResponse:
    choice = _projection_choice_for(container_from(request), aggregate_name)
    return EventViewerAggregateResponse(
        aggregate_name=choice.aggregate_name,
        url_path=choice.url_path,
        aggregates=[
            AggregateSummaryResponse(
                aggregate_id=aggregate.aggregate_id,
                description=aggregate.description,
            )
            for aggregate in choice.aggregate_summary_views()
        ],
    )


@router.get(
    "/api/event-viewer/{aggregate_name}/{uuid_string}", response_model=EventViewerEventsResponse
)
def event_viewer_events(
    aggregate_name: str,
    uuid_string: str,
    request: Request,
    selected_event: Annotated[int, Query(alias="selectedEvent")] = -1,
) -> EventViewerEventsResponse:
    choice = _projection_choice_for(container_from(request), aggregate_name)
    try:
        uuid = UUID(uuid_string)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Aggregate not found"
        ) from exc
    view = aggregate_events_view(choice, uuid, selected_event)
    if view is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aggregate not found")
    return _event_viewer_events_response(view)


@router.get("/api/concerts/{concert_id}", response_model=ConcertResponse)
def get_concert(concert_id: str, request: Request) -> ConcertResponse:
    container = container_from(request)
    concert = container.concert_store.find_by_id(ConcertId.from_str(concert_id))
    if concert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return _concert_response(concert)


@router.post("/api/concerts/{concert_id}/reschedule", status_code=status.HTTP_204_NO_CONTENT)
def reschedule_concert(
    concert_id: str,
    payload: RescheduleConcertRequest,
    request: Request,
) -> None:
    container = container_from(request)
    try:
        container.commands.create_reschedule_command()(
            ConcertId.from_str(concert_id),
            RescheduleParams(payload.show_datetime, payload.doors_time),
        )
    except SchedulingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ConcertNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/api/concerts/{concert_id}/tickets", response_model=TicketOrderResponse)
def purchase_tickets(
    concert_id: str,
    payload: PurchaseTicketsRequest,
    request: Request,
) -> TicketOrderResponse:
    container = container_from(request)
    try:
        ticket_order_id = container.purchase_tickets_use_case.purchase_tickets(
            ConcertId.from_str(concert_id),
            CustomerId(payload.customer_id),
            payload.quantity,
        )
    except CustomerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if ticket_order_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Concert not found")
    return TicketOrderResponse(ticket_order_id=ticket_order_id.id)


def _concert_response(concert: Concert) -> ConcertResponse:
    if concert.id is None:
        msg = "Concert response requires an ID."
        raise RuntimeError(msg)
    return ConcertResponse(
        concert_id=concert.id.id,
        artist=concert.artist,
        ticket_price=concert.ticket_price,
        show_datetime=concert.show_datetime,
        doors_time=concert.doors_time,
        capacity=concert.capacity,
        max_tickets_per_purchase=concert.max_tickets_per_purchase,
        available_ticket_count=concert.available_ticket_count,
        tickets_on_sale=concert.tickets_on_sale,
    )


def _projection_choices_for(container: ApplicationContainer) -> ProjectionChoices:
    return create_projection_choices(
        container.concert_store,
        container.customer_store,
        container.available_concerts_projection,
        container.registered_customers_projection,
    )


def _projection_choice_for(
    container: ApplicationContainer,
    aggregate_name: str,
) -> ProjectionChoice:
    choice = _projection_choices_for(container).choice_for(aggregate_name)
    if choice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Projection not found")
    return choice


def _event_viewer_events_response(view: AggregateEventsView) -> EventViewerEventsResponse:
    return EventViewerEventsResponse(
        uuid=view.uuid,
        selected_event=view.selected_event,
        events=[
            EventViewResponse(
                event_name=event.event_name,
                event_sequence=event.event_sequence,
                fields=[
                    EventFieldResponse(name=field.name, value=field.value) for field in event.fields
                ],
            )
            for event in view.events
        ],
        aggregate_name=view.aggregate_name,
        url_path=view.url_path,
        projected_state=list(view.projected_state),
    )


def _long_date(value: date | datetime | str) -> str:
    date_value = _date_from(value)
    return f"{date_value.strftime('%B')} {date_value.day}, {date_value.year}"


def _date_from(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(value).date()
