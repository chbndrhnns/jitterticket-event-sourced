# Web Route And Template Map

This inventory captures the current Spring MVC and Thymeleaf web surface for the
Python 3.13 migration. It is based on:

- `src/main/java/dev/ted/jitterticket/**/adapter/in/web`
- `src/main/resources/templates`
- `src/main/resources/static`
- `python-3.13-conversion-plan.md`

The conversion plan targets FastAPI first with JSON routes, then Jinja2/HTMX
server-rendered routes. The Jinja routes should keep current public paths,
redirects, form field names, and model/view data shape where practical.

## Route Inventory

| Current route | Method | Controller/action | Template/static file | Form fields | Redirects | Model attributes / view data | Python FastAPI/Jinja target |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/` | GET | Spring Boot static welcome page | `static/index.html`; links `/site.css` and `/concert-with-lights.jpeg` | None | None | Static page only. Main links: `/concerts`, `/event-viewer`, `/concert-sales`. | Serve copied static welcome page through FastAPI `StaticFiles` or an explicit `GET /` HTML route. Keep root asset paths stable unless all templates are updated. |
| `/site.css` | GET | Spring static resource handler | `static/site.css` | None | None | Shared table/list styling and `.numeric-column`. | Serve from `src/jitterticket/adapters/in_web/static/site.css`. |
| `/concert-with-lights.jpeg` | GET | Spring static resource handler | `static/concert-with-lights.jpeg` | None | None | Landing page hero image, 1280x852 JPEG. | Serve from `src/jitterticket/adapters/in_web/static/concert-with-lights.jpeg`. |
| `/concerts` | GET | `ConcertsController.ticketableConcerts` | `concerts.html` | None | None | `concerts`: list of `ConcertView` with `concertId`, `artist`, `showDate`, `showTime`, `ticketPrice`. Template links each row to `/concerts/{concertId}` and `/reschedule/{concertId}`. | Jinja page route `GET /concerts`. JSON counterpart from plan: `GET /api/concerts`. Use a view/response schema equivalent to `ConcertView`. |
| `/concerts/{concertId}` | GET | `PurchaseTicketsController.purchaseTicketsView` | `purchase-tickets.html` | Form rendered with `customerId`, `quantity`. Defaults: `customerId=68f5b2c2-d70d-4992-ad78-c94809ae9a6a`, `quantity=2`. | None | `concert`: `ConcertView`; `ticketOrderForm`: `TicketOrderForm(customerId, quantity)`. | Jinja page route `GET /concerts/{concert_id}`. JSON counterpart from plan: `GET /api/concerts/{concert_id}` for concert detail data. |
| `/concerts/{concertId}` | POST | `PurchaseTicketsController.purchaseTickets` | None | `customerId`, `quantity` | On success, redirects to `/customers/{customerId}/confirmations/{ticketOrderId}`. | None. Uses `PurchaseTicketsUseCase.purchaseTickets(concertId, customerId, quantity)` and expects a ticket order ID. | Jinja form action `POST /concerts/{concert_id}` preserving redirect. JSON counterpart from plan: `POST /api/concerts/{concert_id}/tickets`, preferably returning ticket order/confirmation data without redirect. |
| `/customers/{customerId}/confirmations/{ticketOrderId}` | GET | `CustomersController.viewPurchaseConfirmation` | `purchase-confirmation.html` | None | None | `numberOfTickets`, `artist`, `showDateTime`. Template formats `showDateTime` as `MMMM d, yyyy h:mm a`. | Jinja page route `GET /customers/{customer_id}/confirmations/{ticket_order_id}`. Add a focused JSON route if API clients need confirmation data; the plan only names customer confirmation page routes for Jinja. |
| `/schedule` | GET | `ScheduleConcertController.showScheduleForm` | `schedule-concert.html` | Form rendered with `artist`, `ticketPrice`, `maxCapacity`, `maxPerPurchase`, `showDate`, `showTime`, `doorsTime`. Defaults when no flash model: empty artist/date, `ticketPrice=25`, `showTime=20:00`, `doorsTime=19:00`, `maxCapacity=100`, `maxPerPurchase=8`. | None | `scheduleForm`; optional flash `errorMessage` shown above the form. | Jinja page route `GET /schedule`. Keep form field names stable. |
| `/schedule` | POST | `ScheduleConcertController.scheduleNewConcert` | None | `artist`, `ticketPrice`, `showDate`, `showTime`, `doorsTime`, `maxCapacity`, `maxPerPurchase` | Success redirects to `/concerts`. `SchedulingConflictException` redirects to `/schedule` with flash `errorMessage` and `scheduleForm`. | Redirect flash attributes only on conflict. `ScheduleForm.toParams()` combines browser `showDate` + `showTime`, parses `doorsTime` as `HH:mm`. | Jinja form action `POST /schedule` preserving redirects. JSON counterpart from plan: `POST /api/concerts`; map scheduling conflicts to HTTP 409. |
| `/reschedule/{concertId}` | GET | `RescheduleConcertController.rescheduleConcertView` | `reschedule-concert.html` | Form rendered with `newShowDate`, `newShowTime`, `newDoorsTime`, prefilled from the current concert. | None | `concert`: `ConcertView`; `rescheduleForm`: `RescheduleForm.from(concert)`. | Jinja page route `GET /reschedule/{concert_id}`. |
| `/reschedule/{concertId}` | POST | `RescheduleConcertController.rescheduleConcert` | None | `newShowDate`, `newShowTime`, `newDoorsTime` | Redirects back to `/reschedule/{concertId}`. | None. `RescheduleForm.asCommandParams()` parses browser date/time fields. | Jinja form action `POST /reschedule/{concert_id}` preserving redirect. JSON counterpart from plan: `POST /api/concerts/{concert_id}/reschedule`. |
| `/concert-sales` | GET | `SalesController.viewConcertSalesSummary` | `concert-sales-view.html` | None | None | `salesSummaryViews`: list of `ConcertSalesSummaryView` with `concertId`, `artist`, `showDate`, `ticketsSold`, `totalSales`. | Jinja page route `GET /concert-sales`. JSON counterpart from plan: `GET /api/concert-sales`. |
| `/event-viewer` | GET | `EventViewerController.listProjectionChoices` | `event-viewer/projection-choices.html` | None | None | `projections`: `ProjectionChoice` collection. Current concrete choices expose `aggregateName` and `urlPath`; known links are `/event-viewer/concerts` and `/event-viewer/customers`. | Jinja page route `GET /event-viewer`. JSON counterpart from plan: `GET /api/event-viewer`, or split into projection metadata under `/api/event-viewer/projections`. |
| `/event-viewer/{aggregateName}` | GET | `EventViewerController.listAggregates` | `event-viewer/list-aggregates.html` | None | None | `aggregateName`: display label from `ProjectionChoice` (`Concert` or `Customer`); `urlPath`: `/event-viewer/{choice}`; `aggregates`: list of `AggregateSummaryView(aggregateId, description)`. | Jinja page route `GET /event-viewer/{aggregate_name}`. API shape should expose projection label, URL path, and aggregate summaries. |
| `/event-viewer/{aggregateName}/{uuidString}` | GET | `EventViewerController.showEvents` | `event-viewer/view-events.html` | Query parameter: `selectedEvent`, optional, default `-1`. | None | `uuid`, normalized `selectedEvent`, `events`: reversed list of `EventView(eventName, eventSequence, fields)`, `aggregateName`, `urlPath`, `projectedState`: list of strings from the projection choice. If `selectedEvent` is missing, negative, or greater than the latest sequence, it becomes the latest event sequence. | Jinja page route `GET /event-viewer/{aggregate_name}/{uuid}` with `selected_event` query parameter. API shape should expose event history plus projected state at selected sequence. |

## Template Inventory

| Template | Current route(s) | Inputs it expects | Notes for Jinja conversion |
| --- | --- | --- | --- |
| `concerts.html` | `GET /concerts` | `concerts` list | Convert `th:each`, `th:text`, and route expressions. |
| `purchase-tickets.html` | `GET /concerts/{concertId}` | `concert`, `ticketOrderForm` | Preserve form names `customerId` and `quantity`; action posts to the same concert path. |
| `purchase-confirmation.html` | `GET /customers/{customerId}/confirmations/{ticketOrderId}` | `numberOfTickets`, `artist`, `showDateTime` | Replace Thymeleaf temporal formatting with a Jinja filter/helper. |
| `schedule-concert.html` | `GET /schedule` | `scheduleForm`; optional `errorMessage` | Spring flash attributes need an equivalent FastAPI mechanism, such as session-backed flash, signed cookie, or redirect query/error state. |
| `reschedule-concert.html` | `GET /reschedule/{concertId}` | `concert`, `rescheduleForm` | Preserve browser date/time input values as ISO date and `HH:mm`. |
| `concert-sales-view.html` | `GET /concert-sales` | `salesSummaryViews` list | Uses `.numeric-column` from `site.css`. |
| `event-viewer/projection-choices.html` | `GET /event-viewer` | `projections` | Current choices are derived from `ProjectionChoices`; do not hard-code only concerts if customers remain enabled. |
| `event-viewer/list-aggregates.html` | `GET /event-viewer/{aggregateName}` | `aggregateName`, `urlPath`, `aggregates` | The route variable is the URL key (`concerts` or `customers`), while the displayed label is singular (`Concert` or `Customer`). |
| `event-viewer/view-events.html` | `GET /event-viewer/{aggregateName}/{uuidString}` | `uuid`, `selectedEvent`, `events`, `aggregateName`, `urlPath`, `projectedState` | Template currently contains repeated sample markup in addition to the dynamic event loop; clean up during Jinja conversion if parity tests allow it. |
| `reschedule-confirmation.html` | No current controller route | `concert` | Present but unused. Do not create a Python route for it unless product behavior changes or tests require it. |

## Static Asset Inventory

| File | Current URL | Role | Python target |
| --- | --- | --- | --- |
| `static/index.html` | `/` | Static landing/welcome page. | Copy to `src/jitterticket/adapters/in_web/static/index.html` or convert to a Jinja template if dynamic navigation is needed. |
| `static/site.css` | `/site.css` | Shared CSS for tables, projection choices, and numeric columns. | Copy to `src/jitterticket/adapters/in_web/static/site.css`; keep `/site.css` URL or update all template links. |
| `static/concert-with-lights.jpeg` | `/concert-with-lights.jpeg` | Landing page hero image. | Copy to `src/jitterticket/adapters/in_web/static/concert-with-lights.jpeg`; keep `/concert-with-lights.jpeg` URL or update `index.html`. |

## FastAPI Target Structure

The plan maps inbound web adapters to:

- `src/jitterticket/adapters/in_web/routes.py` for FastAPI routers.
- `src/jitterticket/adapters/in_web/schemas.py` for request and response DTOs.
- `src/jitterticket/adapters/in_web/views.py` for form/view records equivalent to Java records such as `ConcertView`, `ScheduleForm`, `TicketOrderForm`, `RescheduleForm`, `ConcertSalesSummaryView`, `AggregateSummaryView`, and `EventView`.
- `src/jitterticket/adapters/in_web/templates` for converted Jinja templates.
- `src/jitterticket/adapters/in_web/static` for copied static assets.

The plan's JSON-first API targets are:

- `GET /api/concerts`
- `POST /api/concerts`
- `GET /api/concerts/{concert_id}`
- `POST /api/concerts/{concert_id}/tickets`
- `POST /api/concerts/{concert_id}/reschedule`
- `GET /api/concert-sales`
- `GET /api/customers`
- `GET /api/event-viewer`

The server-rendered Jinja routes should then preserve the current page routes
listed above.

## Gaps And Risks To Track

- `python-3.13-conversion-plan.md` lists `/customers` in the current inbound inventory and `GET /api/customers` for the Python API, but the Spring web layer currently has no `GET /customers` page controller. The only customer page route is the purchase confirmation path.
- `reschedule-confirmation.html` is not returned by any current controller. The current POST reschedule behavior redirects back to `/reschedule/{concertId}`.
- Schedule conflict handling currently relies on Spring `RedirectAttributes` flash data. FastAPI/Jinja needs an explicit flash/session/query strategy to preserve the user-entered `scheduleForm` and `errorMessage` after redirect.
- Current controllers generally let invalid UUIDs, missing aggregates, empty event histories, and failed ticket purchases raise exceptions. The plan calls for HTTP 404/409/422/500 mapping on JSON routes; decide whether the Jinja routes should preserve exception behavior or render friendly error pages.
- Date/time formatting is split between browser-form ISO values (`yyyy-MM-dd`, `HH:mm`) and localized display strings (`FormatStyle.LONG` / `SHORT`, plus Thymeleaf temporal formatting). Python should centralize equivalent formatting helpers to avoid template drift.
