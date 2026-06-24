from __future__ import annotations

from datetime import datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AliasedModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class ScheduleConcertRequest(AliasedModel):
    artist: str
    ticket_price: int = Field(validation_alias="ticketPrice", serialization_alias="ticketPrice")
    show_datetime: datetime = Field(
        validation_alias="showDateTime",
        serialization_alias="showDateTime",
    )
    doors_time: time = Field(validation_alias="doorsTime", serialization_alias="doorsTime")
    capacity: int
    max_tickets_per_purchase: int = Field(
        validation_alias="maxTicketsPerPurchase",
        serialization_alias="maxTicketsPerPurchase",
    )


class RescheduleConcertRequest(AliasedModel):
    show_datetime: datetime = Field(
        validation_alias="showDateTime",
        serialization_alias="showDateTime",
    )
    doors_time: time = Field(validation_alias="doorsTime", serialization_alias="doorsTime")


class PurchaseTicketsRequest(AliasedModel):
    customer_id: UUID = Field(validation_alias="customerId", serialization_alias="customerId")
    quantity: int


class ConcertResponse(AliasedModel):
    concert_id: UUID = Field(validation_alias="concertId", serialization_alias="concertId")
    artist: str
    ticket_price: int = Field(validation_alias="ticketPrice", serialization_alias="ticketPrice")
    show_datetime: datetime = Field(
        validation_alias="showDateTime",
        serialization_alias="showDateTime",
    )
    doors_time: time = Field(validation_alias="doorsTime", serialization_alias="doorsTime")
    capacity: int
    max_tickets_per_purchase: int = Field(
        validation_alias="maxTicketsPerPurchase",
        serialization_alias="maxTicketsPerPurchase",
    )
    available_ticket_count: int = Field(
        validation_alias="availableTicketCount",
        serialization_alias="availableTicketCount",
    )
    tickets_on_sale: bool = Field(
        validation_alias="ticketsOnSale",
        serialization_alias="ticketsOnSale",
    )


class AvailableConcertResponse(AliasedModel):
    concert_id: UUID = Field(validation_alias="concertId", serialization_alias="concertId")
    artist: str
    ticket_price: int = Field(validation_alias="ticketPrice", serialization_alias="ticketPrice")
    show_datetime: datetime = Field(
        validation_alias="showDateTime",
        serialization_alias="showDateTime",
    )
    doors_time: time = Field(validation_alias="doorsTime", serialization_alias="doorsTime")


class CreatedConcertResponse(AliasedModel):
    concert_id: UUID = Field(validation_alias="concertId", serialization_alias="concertId")


class TicketOrderResponse(AliasedModel):
    ticket_order_id: UUID = Field(
        validation_alias="ticketOrderId",
        serialization_alias="ticketOrderId",
    )


class ConcertSalesSummaryResponse(AliasedModel):
    concert_id: UUID = Field(validation_alias="concertId", serialization_alias="concertId")
    artist: str
    show_datetime: datetime = Field(
        validation_alias="showDateTime",
        serialization_alias="showDateTime",
    )
    total_quantity: int = Field(
        validation_alias="totalQuantity",
        serialization_alias="totalQuantity",
    )
    total_sales: int = Field(validation_alias="totalSales", serialization_alias="totalSales")


class RegisteredCustomerResponse(AliasedModel):
    customer_id: UUID = Field(validation_alias="customerId", serialization_alias="customerId")
    customer_name: str = Field(
        validation_alias="customerName",
        serialization_alias="customerName",
    )


class ProjectionChoiceResponse(AliasedModel):
    aggregate_name: str = Field(
        validation_alias="aggregateName",
        serialization_alias="aggregateName",
    )
    url_path: str = Field(validation_alias="urlPath", serialization_alias="urlPath")


class AggregateSummaryResponse(AliasedModel):
    aggregate_id: str = Field(validation_alias="aggregateId", serialization_alias="aggregateId")
    description: str


class EventFieldResponse(AliasedModel):
    name: str
    value: str


class EventViewResponse(AliasedModel):
    event_name: str = Field(validation_alias="eventName", serialization_alias="eventName")
    event_sequence: int = Field(
        validation_alias="eventSequence",
        serialization_alias="eventSequence",
    )
    fields: list[EventFieldResponse]


class EventViewerAggregateResponse(AliasedModel):
    aggregate_name: str = Field(
        validation_alias="aggregateName",
        serialization_alias="aggregateName",
    )
    url_path: str = Field(validation_alias="urlPath", serialization_alias="urlPath")
    aggregates: list[AggregateSummaryResponse]


class EventViewerEventsResponse(AliasedModel):
    uuid: str
    selected_event: int = Field(
        validation_alias="selectedEvent",
        serialization_alias="selectedEvent",
    )
    events: list[EventViewResponse]
    aggregate_name: str = Field(
        validation_alias="aggregateName",
        serialization_alias="aggregateName",
    )
    url_path: str = Field(validation_alias="urlPath", serialization_alias="urlPath")
    projected_state: list[str] = Field(
        validation_alias="projectedState",
        serialization_alias="projectedState",
    )
