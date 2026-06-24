from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from random import Random
from typing import Protocol
from uuid import UUID, uuid5

from jitterticket.application.event_store import EventStore
from jitterticket.application.use_cases import PurchaseTicketsUseCase
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import ConcertEvent, CustomerEvent
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId

DEFAULT_LARGE_CUSTOMER_COUNT = 1_000
DEFAULT_LARGE_CONCERT_COUNT = 100
DEFAULT_LARGE_SAMPLE_SEED = 313

SMALL_SAMPLE_FIRST_CUSTOMER_ID = CustomerId.from_str("68f5b2c2-d70d-4992-ad78-c94809ae9a6a")
SMALL_SAMPLE_ANOTHER_CUSTOMER_ID = CustomerId.from_str("123e4567-e89b-42d3-a456-556642440000")
SONIC_WAVES_CONCERT_ID = ConcertId.from_str("123e4567-e89b-42d3-a456-556642440001")
SMALL_SAMPLE_SONIC_WAVES_TICKET_ORDER_ID = TicketOrderId.from_str(
    "123e4567-e89b-42d3-a456-556642440002"
)

_SAMPLE_DATA_NAMESPACE = UUID("0f09f4d1-a390-4f17-b6a7-3e6b91d6c348")
_MIDNIGHT_REBELS_CONCERT_ID = ConcertId.from_str("123e4567-e89b-42d3-a456-556642440003")
logger = logging.getLogger(__name__)


class SampleDataContainer(Protocol):
    customer_store: EventStore[CustomerId, CustomerEvent, Customer]
    concert_store: EventStore[ConcertId, ConcertEvent, Concert]


@dataclass(frozen=True)
class SampleDataResult:
    customers_created: int = 0
    concerts_created: int = 0
    ticket_orders_created: int = 0

    def plus(self, other: SampleDataResult) -> SampleDataResult:
        return SampleDataResult(
            customers_created=self.customers_created + other.customers_created,
            concerts_created=self.concerts_created + other.concerts_created,
            ticket_orders_created=self.ticket_orders_created + other.ticket_orders_created,
        )


@dataclass(frozen=True)
class _SmallConcertTemplate:
    concert_id: ConcertId
    artist: str
    ticket_price: int
    days_from_now: int
    show_hour: int
    show_minute: int
    doors_hour: int
    doors_minute: int
    capacity: int
    max_tickets_per_purchase: int


_SMALL_CONCERT_TEMPLATES = (
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440004"),
        "Blue Note Quartet",
        35,
        83,
        19,
        30,
        18,
        30,
        75,
        2,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440005"),
        "Stella Nova",
        65,
        5,
        20,
        0,
        18,
        30,
        250,
        6,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440006"),
        "Woodland Echoes",
        30,
        73,
        16,
        0,
        15,
        0,
        120,
        4,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440007"),
        "Pulse Wave",
        40,
        39,
        22,
        30,
        21,
        0,
        180,
        5,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440008"),
        "Metropolitan Symphony",
        70,
        81,
        19,
        0,
        18,
        0,
        200,
        3,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-556642440009"),
        "Cosmic Drift",
        45,
        109,
        20,
        0,
        19,
        0,
        130,
        4,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-55664244000a"),
        "Lyrical Storm",
        50,
        31,
        21,
        0,
        19,
        30,
        175,
        4,
    ),
    _SmallConcertTemplate(
        ConcertId.from_str("123e4567-e89b-42d3-a456-55664244000b"),
        "Jagged Arrays",
        50,
        34,
        20,
        0,
        19,
        0,
        150,
        6,
    ),
)

_ARTISTS = (
    "The Electric Vibrations",
    "Neon Dreams",
    "Solar Flare",
    "Midnight Pulse",
    "Acoustic Echo",
    "Quantum Harmony",
    "The Velvet Rhythms",
    "Lunar Shadows",
    "Cyber Soul",
    "Infinite Loop",
    "Starlight Symphony",
    "Bass Drop Theory",
    "The Echo Chamber",
    "Golden Hour",
    "Silver Lining",
    "Desert Wind",
    "Ocean Breeze",
    "Mountain Peak",
    "Urban Jungle",
    "Forest Whisper",
)
_FIRST_NAMES = (
    "Alice",
    "Bob",
    "Charlie",
    "Diana",
    "Edward",
    "Fiona",
    "George",
    "Hannah",
    "Ian",
    "Julia",
    "Kevin",
    "Laura",
    "Michael",
    "Nina",
    "Oscar",
    "Paula",
    "Quinn",
    "Rose",
    "Steven",
    "Tanya",
)
_LAST_NAMES = (
    "Adams",
    "Baker",
    "Clark",
    "Davis",
    "Evans",
    "Frank",
    "Ghosh",
    "Hills",
    "Irwin",
    "Jones",
    "Klein",
    "Lopez",
    "Mason",
    "Nolan",
    "Owen",
    "Perez",
    "Quinn",
    "Ross",
    "Smith",
    "Tyler",
)


def populate_small_sample_data(
    container: SampleDataContainer,
    *,
    now: datetime | None = None,
) -> SampleDataResult:
    return populate_small_sample_data_in_stores(
        container.customer_store,
        container.concert_store,
        now=now,
    )


def populate_small_sample_data_in_stores(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    *,
    now: datetime | None = None,
) -> SampleDataResult:
    logger.info("Populating small sample data")
    sample_now = now or datetime.now()
    result = SampleDataResult(
        customers_created=_populate_small_sample_customers(customer_store),
        concerts_created=_populate_small_sample_concerts(concert_store, sample_now),
    )
    if _purchase_if_missing(
        customer_store,
        concert_store,
        SMALL_SAMPLE_FIRST_CUSTOMER_ID,
        SONIC_WAVES_CONCERT_ID,
        3,
        SMALL_SAMPLE_SONIC_WAVES_TICKET_ORDER_ID,
    ):
        result = result.plus(SampleDataResult(ticket_orders_created=1))
    logger.info(
        "Completed small sample data: %s customers, %s concerts, %s ticket orders created",
        result.customers_created,
        result.concerts_created,
        result.ticket_orders_created,
    )
    return result


def populate_large_sample_data(
    container: SampleDataContainer,
    *,
    now: datetime | None = None,
    customer_count: int = DEFAULT_LARGE_CUSTOMER_COUNT,
    concert_count: int = DEFAULT_LARGE_CONCERT_COUNT,
    seed: int = DEFAULT_LARGE_SAMPLE_SEED,
) -> SampleDataResult:
    return populate_large_sample_data_in_stores(
        container.customer_store,
        container.concert_store,
        now=now,
        customer_count=customer_count,
        concert_count=concert_count,
        seed=seed,
    )


def populate_large_sample_data_in_stores(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    *,
    now: datetime | None = None,
    customer_count: int = DEFAULT_LARGE_CUSTOMER_COUNT,
    concert_count: int = DEFAULT_LARGE_CONCERT_COUNT,
    seed: int = DEFAULT_LARGE_SAMPLE_SEED,
) -> SampleDataResult:
    _validate_count("customer_count", customer_count)
    _validate_count("concert_count", concert_count)

    started_at = datetime.now()
    logger.info(
        "Populating large sample data: %s customers, %s concerts, seed %s",
        customer_count,
        concert_count,
        seed,
    )
    sample_now = now or datetime.now()
    customers_created = 0
    concerts_created = 0
    ticket_orders_created = 0
    customers: list[Customer] = []
    concerts: list[Concert] = []

    for index in range(customer_count):
        customer_id = large_sample_customer_id(index, seed=seed)
        first_name, last_name = _large_customer_names(index, seed)
        name = f"{first_name} {last_name} {index}"
        email = f"{first_name.lower()}.{last_name.lower()}{index}@example.com"
        customer, created = _load_or_register_customer(customer_store, customer_id, name, email)
        customers.append(customer)
        if created:
            customers_created += 1
    logger.info("Created %s large sample customers", customers_created)

    for index in range(concert_count):
        concert, created = _load_or_save_concert(
            concert_store,
            _large_sample_concert(index, sample_now, concert_count, seed),
        )
        concerts.append(concert)
        if created:
            concerts_created += 1
    logger.info("Created %s large sample concerts", concerts_created)

    logger.info(
        "Creating large sample ticket orders: %s potential orders",
        customer_count * concert_count,
    )
    for concert_index, concert in enumerate(concerts):
        concert_id = _require_concert_id(concert)
        concert_orders_before = ticket_orders_created
        changed_customers: list[Customer] = []
        for customer_index, customer in enumerate(customers):
            customer_id = _require_customer_id(customer)
            ticket_order_id = large_sample_ticket_order_id(
                concert_index,
                customer_index,
                seed=seed,
            )
            if customer.ticket_order_for(ticket_order_id) is not None:
                continue

            quantity = _large_ticket_quantity(concert_index, customer_index, seed)
            concert.sell_tickets_to(customer_id, quantity)
            customer.purchase_tickets(concert, ticket_order_id, quantity)
            changed_customers.append(customer)
            ticket_orders_created += 1

        if changed_customers:
            concert_store.save(concert)
            for customer in changed_customers:
                customer_store.save(customer)
        logger.info(
            "Created %s ticket orders for large sample concert %s "
            "(%s/%s concerts, %s/%s total orders)",
            ticket_orders_created - concert_orders_before,
            concert_id,
            concert_index + 1,
            concert_count,
            ticket_orders_created,
            customer_count * concert_count,
        )

    result = SampleDataResult(customers_created, concerts_created, ticket_orders_created)
    logger.info(
        "Completed large sample data in %s: %s customers, %s concerts, %s ticket orders created",
        datetime.now() - started_at,
        result.customers_created,
        result.concerts_created,
        result.ticket_orders_created,
    )
    return result


def large_sample_customer_id(
    index: int,
    *,
    seed: int = DEFAULT_LARGE_SAMPLE_SEED,
) -> CustomerId:
    _validate_index(index)
    return CustomerId(_sample_uuid(f"large:{seed}:customer:{index}"))


def large_sample_concert_id(
    index: int,
    *,
    seed: int = DEFAULT_LARGE_SAMPLE_SEED,
) -> ConcertId:
    _validate_index(index)
    return ConcertId(_sample_uuid(f"large:{seed}:concert:{index}"))


def large_sample_ticket_order_id(
    concert_index: int,
    customer_index: int,
    *,
    seed: int = DEFAULT_LARGE_SAMPLE_SEED,
) -> TicketOrderId:
    _validate_index(concert_index)
    _validate_index(customer_index)
    name = f"large:{seed}:ticket-order:{concert_index}:{customer_index}"
    return TicketOrderId(_sample_uuid(name))


def _populate_small_sample_customers(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
) -> int:
    created = 0
    if _register_customer_if_missing(
        customer_store,
        SMALL_SAMPLE_FIRST_CUSTOMER_ID,
        "First Customer",
        "first@example.com",
    ):
        created += 1
    if _register_customer_if_missing(
        customer_store,
        SMALL_SAMPLE_ANOTHER_CUSTOMER_ID,
        "Another Customer",
        "another@example.com",
    ):
        created += 1
    return created


def _populate_small_sample_concerts(
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    now: datetime,
) -> int:
    created = 0
    if _save_sonic_waves_concert_if_missing(concert_store, now):
        created += 1
    if _save_concert_if_missing(
        concert_store,
        Concert.schedule(
            _MIDNIGHT_REBELS_CONCERT_ID,
            "Midnight Rebels",
            55,
            now + timedelta(seconds=10),
            time(20, 0),
            150,
            4,
        ),
    ):
        created += 1
    for template in _SMALL_CONCERT_TEMPLATES:
        if _save_concert_if_missing(concert_store, _small_sample_concert(template, now)):
            created += 1
    return created


def _save_sonic_waves_concert_if_missing(
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    now: datetime,
) -> bool:
    if concert_store.find_by_id(SONIC_WAVES_CONCERT_ID) is not None:
        return False

    concert = Concert.schedule(
        SONIC_WAVES_CONCERT_ID,
        "The Sonic Waves",
        45,
        _days_from_now_at(now, 26, 20, 0),
        time(19, 0),
        100,
        8,
    )
    concert.reschedule_to(_days_from_now_at(now, 33, 21, 0), time(20, 0))
    for index, quantity in enumerate((8, 4, 2, 1, 2)):
        concert.sell_tickets_to(_small_presale_customer_id(index), quantity)
    concert_store.save(concert)
    return True


def _small_sample_concert(template: _SmallConcertTemplate, now: datetime) -> Concert:
    return Concert.schedule(
        template.concert_id,
        template.artist,
        template.ticket_price,
        _days_from_now_at(now, template.days_from_now, template.show_hour, template.show_minute),
        time(template.doors_hour, template.doors_minute),
        template.capacity,
        template.max_tickets_per_purchase,
    )


def _large_sample_concert(
    index: int,
    now: datetime,
    concert_count: int,
    seed: int,
) -> Concert:
    rng = Random(f"{seed}:concert:{index}")
    artist = f"{rng.choice(_ARTISTS)} {index}"
    days_window = max(concert_count, 1)
    return Concert.schedule(
        large_sample_concert_id(index, seed=seed),
        artist,
        20 + rng.randrange(180),
        _days_from_now_at(now, 10 + rng.randrange(days_window), 19, 0),
        time(18, 0),
        5_000 + rng.randrange(5_000),
        10,
    )


def _register_customer_if_missing(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    customer_id: CustomerId,
    name: str,
    email: str,
) -> bool:
    if customer_store.find_by_id(customer_id) is not None:
        return False
    customer_store.save(Customer.register(customer_id, name, email))
    return True


def _load_or_register_customer(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    customer_id: CustomerId,
    name: str,
    email: str,
) -> tuple[Customer, bool]:
    existing = customer_store.find_by_id(customer_id)
    if existing is not None:
        return existing, False
    customer = Customer.register(customer_id, name, email)
    customer_store.save(customer)
    return customer, True


def _save_concert_if_missing(
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    concert: Concert,
) -> bool:
    if concert.id is None:
        msg = "Sample concerts must have IDs."
        raise RuntimeError(msg)
    if concert_store.find_by_id(concert.id) is not None:
        return False
    concert_store.save(concert)
    return True


def _load_or_save_concert(
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    concert: Concert,
) -> tuple[Concert, bool]:
    concert_id = _require_concert_id(concert)
    existing = concert_store.find_by_id(concert_id)
    if existing is not None:
        return existing, False
    concert_store.save(concert)
    return concert, True


def _purchase_if_missing(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    customer_id: CustomerId,
    concert_id: ConcertId,
    quantity: int,
    ticket_order_id: TicketOrderId,
) -> bool:
    customer = customer_store.find_by_id(customer_id)
    if customer is None:
        msg = f"Sample customer does not exist: {customer_id}"
        raise RuntimeError(msg)
    if customer.ticket_order_for(ticket_order_id) is not None:
        return False

    concert = concert_store.find_by_id(concert_id)
    if concert is None:
        msg = f"Sample concert does not exist: {concert_id}"
        raise RuntimeError(msg)

    use_case = PurchaseTicketsUseCase(
        concert_store,
        customer_store,
        ticket_order_id_factory=lambda: ticket_order_id,
    )
    created_ticket_order_id = use_case.purchase_tickets(concert_id, customer_id, quantity)
    if created_ticket_order_id is None:
        msg = f"Sample concert disappeared before purchase: {concert_id}"
        raise RuntimeError(msg)
    return True


def _large_customer_names(index: int, seed: int) -> tuple[str, str]:
    rng = Random(f"{seed}:customer:{index}")
    return rng.choice(_FIRST_NAMES), rng.choice(_LAST_NAMES)


def _large_ticket_quantity(concert_index: int, customer_index: int, seed: int) -> int:
    value = _sample_uuid(f"large:{seed}:ticket-quantity:{concert_index}:{customer_index}")
    return 2 if value.int % 2 == 0 else 4


def _require_customer_id(customer: Customer) -> CustomerId:
    customer_id = customer.id
    if customer_id is None:
        msg = "Sample customers must have IDs."
        raise RuntimeError(msg)
    return customer_id


def _require_concert_id(concert: Concert) -> ConcertId:
    concert_id = concert.id
    if concert_id is None:
        msg = "Sample concerts must have IDs."
        raise RuntimeError(msg)
    return concert_id


def _small_presale_customer_id(index: int) -> CustomerId:
    return CustomerId(_sample_uuid(f"small:sonic-waves-presale-customer:{index}"))


def _days_from_now_at(now: datetime, days: int, hour: int, minute: int) -> datetime:
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start_of_day + timedelta(days=days, hours=hour, minutes=minute)


def _sample_uuid(name: str) -> UUID:
    return uuid5(_SAMPLE_DATA_NAMESPACE, name)


def _validate_count(name: str, count: int) -> None:
    if count < 0:
        msg = f"{name} must not be negative."
        raise ValueError(msg)


def _validate_index(index: int) -> None:
    if index < 0:
        msg = "Sample data indexes must not be negative."
        raise ValueError(msg)
