# Event Compatibility Inventory

This inventory captures the persisted event contract the Python 3.13 port must
understand. It is based on:

- `src/main/java/dev/ted/jitterticket/eventsourced/domain/**/*.java`
- `src/main/java/dev/ted/jitterticket/eventsourced/adapter/out/store/EventDto.java`
- `src/main/java/dev/ted/jitterticket/eventsourced/adapter/out/store/jdbc/*.java`
- `src/main/resources/schema.sql`
- `python-3.13-conversion-plan.md`

## Storage Contract

Java stores events in the `events` table:

| Column | Java type | Python target | Compatibility notes |
| --- | --- | --- | --- |
| `aggregate_root_id` | `UUID` | `uuid.UUID` | Aggregate ID column. For concert events this must equal `concertId.id`; for customer events this must equal `customerId.id`. |
| `event_sequence` | `BIGSERIAL` / `Long` | `int` | Global sequence assigned by the store. Starts at 1 in PostgreSQL. Preserve historical values; never resequence. |
| `event_type` | `TEXT` | `str` | Current values are Java fully-qualified class names from `event.getClass().getName()`. Python needs an explicit registry. |
| `json` | `TEXT` | JSON string | Payload JSON. Java omits `eventSequence`; Python should set `event_sequence` from the row, not from payload. |
| `created_at` | `TIMESTAMP WITH TIME ZONE` / `OffsetDateTime` | timezone-aware `datetime` metadata | Database-created timestamp. Keep UTC metadata; do not confuse it with domain show times. |
| `version` | `INTEGER DEFAULT 1` | `int` | Current Java writer sets `1`. Keep `1` initially and add upcasters before changing payload shape. |

`EventDto.from(...)` writes `event_type` as the Java fully-qualified class name
and serializes payload with Jackson mixins. `EventDto.toDomain()` resolves the
class with `Class.forName(eventType)`, deserializes `json`, then overwrites the
domain event sequence from the stored `event_sequence` column.

The conversion plan recommends supporting both Java event type names and new
stable aliases. The proposed aliases are:

| Java event type | Proposed Python alias |
| --- | --- |
| `dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled` | `concert.scheduled.v1` |
| `dev.ted.jitterticket.eventsourced.domain.concert.ConcertRescheduled` | `concert.rescheduled.v1` |
| `dev.ted.jitterticket.eventsourced.domain.concert.TicketsSold` | `concert.tickets_sold.v1` |
| `dev.ted.jitterticket.eventsourced.domain.concert.TicketSalesStopped` | `concert.ticket_sales_stopped.v1` |
| `dev.ted.jitterticket.eventsourced.domain.customer.CustomerRegistered` | `customer.registered.v1` |
| `dev.ted.jitterticket.eventsourced.domain.customer.TicketsPurchased` | `customer.tickets_purchased.v1` |

## Cross-Cutting JSON Formats

- JSON field names are Java-style camelCase. Python domain dataclasses should use
  snake_case fields and serializer aliases for the Java names.
- Java ID value objects serialize as nested objects, not plain strings:
  - `ConcertId(UUID id)` -> `{"id":"<uuid>"}`
  - `CustomerId(UUID id)` -> `{"id":"<uuid>"}`
  - `TicketOrderId(UUID id)` -> `{"id":"<uuid>"}`
- The conversion plan says Python should use UUID values as strings. That is a
  useful Python-native target, but strict compatibility requires reading the
  current Java nested-ID object shape. If Java must read Python-created rows,
  Python should continue writing nested ID objects while using Java
  fully-qualified `event_type` values.
- Domain date/time payloads are Java local values with no timezone:
  - `LocalDateTime` currently writes ISO strings such as
    `"2026-02-19T20:00:00"`.
  - `LocalTime` currently writes ISO strings such as `"19:00:00"`.
  - Existing CSV tests also prove the Java reader accepts older array shapes
    such as `[2025,10,10,20,0]` and `[19,0]`. PostgreSQL rows written by the
    current `EventDto` use strings, but a tolerant Python reader should accept
    arrays if CSV compatibility is retained.
- `eventSequence` is included in mixin constructors but is ignored during
  serialization. If a historical JSON blob contains `eventSequence`, Python
  should ignore it and prefer the row's `event_sequence`.
- Integer money fields are stored as whole-number `int` values:
  `ticketPrice`, `totalPaid`, and `paidAmount`. There is no decimal currency
  type in the current event contract.

## Event Inventory

### ConcertScheduled

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled` |
| Aggregate family | Concert |
| Aggregate ID source | `concertId.id` |
| Python target dataclass | `ConcertScheduled` |
| Python target fields | `event_sequence: int \| None`, `concert_id: ConcertId`, `artist: str`, `ticket_price: int`, `show_datetime: datetime`, `doors_time: time`, `capacity: int`, `max_tickets_per_purchase: int` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `concertId` | `ConcertId` | `concert_id` | Current Java shape `{"id":"<uuid>"}`. |
| `artist` | `String` | `artist` | JSON string. |
| `ticketPrice` | `int` | `ticket_price` | JSON integer. |
| `showDateTime` | `LocalDateTime` | `show_datetime` | ISO local datetime string, for example `"2026-02-19T20:00:00"`; legacy array input may exist in CSV fixtures. |
| `doorsTime` | `LocalTime` | `doors_time` | ISO local time string, for example `"19:00:00"`; legacy array input may exist in CSV fixtures. |
| `capacity` | `int` | `capacity` | JSON integer. |
| `maxTicketsPerPurchase` | `int` | `max_tickets_per_purchase` | JSON integer. |

Compatibility risks:

- Java-shaped JSON uses `concertId` as a nested object. A Python serializer that
  writes `"concertId":"<uuid>"` is not proven Java-readable.
- `showDateTime` is a naive local datetime. Do not attach or convert time zones
  during domain serialization.
- This event initializes several projections, so failure to register both the
  Java event type and any Python alias will produce empty or partial projections.

### ConcertRescheduled

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.concert.ConcertRescheduled` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.concert.ConcertRescheduled` |
| Aggregate family | Concert |
| Aggregate ID source | `concertId.id` |
| Python target dataclass | `ConcertRescheduled` |
| Python target fields | `event_sequence: int \| None`, `concert_id: ConcertId`, `new_show_datetime: datetime`, `new_doors_time: time` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `concertId` | `ConcertId` | `concert_id` | Current Java shape `{"id":"<uuid>"}`. |
| `newShowDateTime` | `LocalDateTime` | `new_show_datetime` | ISO local datetime string, for example `"2025-11-10T20:00:00"`; legacy array input may exist in CSV fixtures. |
| `newDoorsTime` | `LocalTime` | `new_doors_time` | ISO local time string, for example `"19:00:00"`; legacy array input may exist in CSV fixtures. |

Compatibility risks:

- Same nested-ID and naive-date risks as `ConcertScheduled`.
- The Java domain only emits this event when the new date is after the current
  date and no tickets have been sold. Python should preserve that behavior
  before adding validation changes.

### TicketsSold

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.concert.TicketsSold` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.concert.TicketsSold` |
| Aggregate family | Concert |
| Aggregate ID source | `concertId.id` |
| Python target dataclass | `TicketsSold` |
| Python target fields | `event_sequence: int \| None`, `concert_id: ConcertId`, `quantity: int`, `total_paid: int` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `concertId` | `ConcertId` | `concert_id` | Current Java shape `{"id":"<uuid>"}`. |
| `quantity` | `int` | `quantity` | JSON integer. |
| `totalPaid` | `int` | `total_paid` | JSON integer, calculated in Java as `quantity * ticketPrice`. |

Compatibility risks:

- `totalPaid` is stored denormalized in the event. Python must preserve the
  stored value when reading history instead of recalculating from a possibly
  changed concert price.
- `PurchaseTicketsUseCase` writes the concert-side `TicketsSold` before the
  customer-side `TicketsPurchased`; preserving that order matters for global
  sequence and projection behavior.

### TicketSalesStopped

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.concert.TicketSalesStopped` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.concert.TicketSalesStopped` |
| Aggregate family | Concert |
| Aggregate ID source | `concertId.id` |
| Python target dataclass | `TicketSalesStopped` |
| Python target fields | `event_sequence: int \| None`, `concert_id: ConcertId` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `concertId` | `ConcertId` | `concert_id` | Current Java shape `{"id":"<uuid>"}`. |

Compatibility risks:

- This is a payload-light event, so compatibility depends mostly on preserving
  the Java `event_type` mapping and `concertId` shape.
- The concert-started processor subscribes to this event; alias-only filtering
  would miss Java-created rows unless the registry expands desired event types
  to all compatible stored names.

### CustomerRegistered

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.customer.CustomerRegistered` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.customer.CustomerRegistered` |
| Aggregate family | Customer |
| Aggregate ID source | `customerId.id` |
| Python target dataclass | `CustomerRegistered` |
| Python target fields | `event_sequence: int \| None`, `customer_id: CustomerId`, `customer_name: str`, `email: str` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `customerId` | `CustomerId` | `customer_id` | Current Java shape `{"id":"<uuid>"}`. |
| `customerName` | `String` | `customer_name` | JSON string. |
| `email` | `String` | `email` | JSON string. No current validation format is encoded in the event. |

Compatibility risks:

- `customerName` is the persisted event field even though the aggregate query
  property is `name()`. Python should not rename the JSON field to `name` for
  compatible reads or writes.
- The Java `CustomerId` class has `createRandom()` but no `from(String)` helper.
  Python should still support parsing stored UUID strings into `CustomerId`.

### TicketsPurchased

| Item | Value |
| --- | --- |
| Java class | `dev.ted.jitterticket.eventsourced.domain.customer.TicketsPurchased` |
| Java `event_type` string | `dev.ted.jitterticket.eventsourced.domain.customer.TicketsPurchased` |
| Aggregate family | Customer |
| Aggregate ID source | `customerId.id` |
| Python target dataclass | `TicketsPurchased` |
| Python target fields | `event_sequence: int \| None`, `customer_id: CustomerId`, `ticket_order_id: TicketOrderId`, `concert_id: ConcertId`, `quantity: int`, `paid_amount: int` |

| Java JSON field | Java payload type | Python field | Format |
| --- | --- | --- | --- |
| `customerId` | `CustomerId` | `customer_id` | Current Java shape `{"id":"<uuid>"}`. |
| `ticketOrderId` | `TicketOrderId` | `ticket_order_id` | Current Java shape `{"id":"<uuid>"}`. |
| `concertId` | `ConcertId` | `concert_id` | Current Java shape `{"id":"<uuid>"}`. |
| `quantity` | `int` | `quantity` | JSON integer. |
| `paidAmount` | `int` | `paid_amount` | JSON integer, calculated in Java as `quantity * concert.ticketPrice()`. |

Compatibility risks:

- This event references both customer and concert IDs, all using nested Java ID
  objects. A flat-UUID-only parser would lose strict Java-row compatibility.
- `paidAmount` is stored as the historical paid amount. Python should not
  recompute it when replaying.
- This event is saved after the corresponding `TicketsSold` event in the current
  use case. A transaction improvement in Python should preserve logical write
  order.

## Registry Requirements

Python should have a registry entry for every Java `event_type` string above and
for every Python alias it chooses to write. A registry entry needs:

- stored event type string
- Python dataclass
- aggregate family (`concert` or `customer`)
- payload decoder accepting Java-shaped JSON
- payload encoder for the selected write mode

For event filtering, callers that ask for a Python class should expand to all
stored names for that class. For example, filtering for `ConcertScheduled`
should match both
`dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled` and
`concert.scheduled.v1` if both can appear in the database.

Unknown event types should fail loudly during deserialization. Silent drops would
make aggregate reconstitution and projection rebuilds incorrect.

## Notable Compatibility Risks

1. Java fully-qualified class names are persisted data. Moving or renaming Java
   classes already breaks Java deserialization; Python must avoid deriving
   compatibility names from Python module paths.
2. The conversion plan's UUID-string target conflicts with the current Java
   nested-ID JSON shape. Strict compatibility requires at least read support for
   nested IDs, and Java-readable new writes require nested IDs.
3. Domain event datetimes are timezone-free local values. Python should use
   naive `datetime`/`time` values for payloads while keeping `created_at`
   metadata timezone-aware and UTC.
4. `event_sequence` belongs to the storage record, not the JSON payload. Python
   should omit it from JSON and set it after decoding.
5. Current schema uses `PRIMARY KEY (aggregate_root_id, event_sequence)`, while
   Java `EventDbo` treats `event_sequence` as the entity ID. The migration plan
   says to preserve the current schema first and defer primary-key changes.
6. Current PostgreSQL JSON writes use ISO date/time strings, but CSV tests show
   the Java reader can accept legacy array date/time values. Decide explicitly
   whether Python CSV compatibility includes those arrays.
7. Integer money fields are not typed as currency/decimal. Changing them to
   decimal values would be a schema/versioned event change, not a transparent
   Python refactor.
