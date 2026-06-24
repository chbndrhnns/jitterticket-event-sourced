from __future__ import annotations

from datetime import datetime, time
from uuid import UUID

from pydantic import BaseModel, Field


class ScheduleConcertRequest(BaseModel):
    artist: str
    ticket_price: int = Field(alias="ticketPrice")
    show_datetime: datetime = Field(alias="showDateTime")
    doors_time: time = Field(alias="doorsTime")
    capacity: int
    max_tickets_per_purchase: int = Field(alias="maxTicketsPerPurchase")


class RescheduleConcertRequest(BaseModel):
    show_datetime: datetime = Field(alias="showDateTime")
    doors_time: time = Field(alias="doorsTime")


class PurchaseTicketsRequest(BaseModel):
    customer_id: UUID = Field(alias="customerId")
    quantity: int


class ConcertResponse(BaseModel):
    concert_id: UUID = Field(alias="concertId")
    artist: str
    ticket_price: int = Field(alias="ticketPrice")
    show_datetime: datetime = Field(alias="showDateTime")
    doors_time: time = Field(alias="doorsTime")
    capacity: int
    max_tickets_per_purchase: int = Field(alias="maxTicketsPerPurchase")
    available_ticket_count: int = Field(alias="availableTicketCount")
    tickets_on_sale: bool = Field(alias="ticketsOnSale")


class AvailableConcertResponse(BaseModel):
    concert_id: UUID = Field(alias="concertId")
    artist: str
    ticket_price: int = Field(alias="ticketPrice")
    show_datetime: datetime = Field(alias="showDateTime")
    doors_time: time = Field(alias="doorsTime")


class CreatedConcertResponse(BaseModel):
    concert_id: UUID = Field(alias="concertId")


class TicketOrderResponse(BaseModel):
    ticket_order_id: UUID = Field(alias="ticketOrderId")


class ConcertSalesSummaryResponse(BaseModel):
    concert_id: UUID = Field(alias="concertId")
    artist: str
    show_datetime: datetime = Field(alias="showDateTime")
    total_quantity: int = Field(alias="totalQuantity")
    total_sales: int = Field(alias="totalSales")


class RegisteredCustomerResponse(BaseModel):
    customer_id: UUID = Field(alias="customerId")
    customer_name: str = Field(alias="customerName")


class ProjectionChoiceResponse(BaseModel):
    aggregate_name: str = Field(alias="aggregateName")
    url_path: str = Field(alias="urlPath")


class AggregateSummaryResponse(BaseModel):
    aggregate_id: str = Field(alias="aggregateId")
    description: str


class EventFieldResponse(BaseModel):
    name: str
    value: str


class EventViewResponse(BaseModel):
    event_name: str = Field(alias="eventName")
    event_sequence: int = Field(alias="eventSequence")
    fields: list[EventFieldResponse]


class EventViewerAggregateResponse(BaseModel):
    aggregate_name: str = Field(alias="aggregateName")
    url_path: str = Field(alias="urlPath")
    aggregates: list[AggregateSummaryResponse]


class EventViewerEventsResponse(BaseModel):
    uuid: str
    selected_event: int = Field(alias="selectedEvent")
    events: list[EventViewResponse]
    aggregate_name: str = Field(alias="aggregateName")
    url_path: str = Field(alias="urlPath")
    projected_state: list[str] = Field(alias="projectedState")
