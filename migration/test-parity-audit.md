# Java Test Parity Audit

This audit maps the removed Java test classes to the current Python pytest coverage.
It is based on the tracked Java test list from Git history and the current Python test suite.

The fair comparison is **not** Java test class count versus pytest case count. Java test
classes contain many test methods, and several methods are parameterized. Counting annotated
JUnit test methods and explicit parameter-source expansions gives this baseline:

| Metric | Count | Notes |
| --- | ---: | --- |
| Java test classes audited | 45 | Includes `*Test.java` and `JitterTicketEventSourcedApplicationTests.java`; excludes non-test support/config classes. |
| Java annotated test methods | 201 | Counts `@Test` and `@ParameterizedTest` methods. |
| Estimated Java JUnit invocations | 241 | Expands explicit `@MethodSource`, `@CsvSource`, and `@ValueSource` cases visible in source. |
| Current Python pytest cases | 132 | From `uv run --group dev pytest --collect-only -q`. |

That means the Python port has substantially fewer test cases than the Java implementation.
Some reduction is intentional because the Python architecture collapsed Spring/JDBC/CSV support
classes and because several Python tests cover end-to-end behavior, but this audit now decides
each Java test method as either ported, covered by an explicit Python design replacement, or
not needed because the tested Java component was removed.

Status values:

- `Ported`: direct Python tests cover the same behavior.
- `Covered indirectly`: behavior is exercised through broader Python tests rather than a one-class-to-one-file port.
- `Python design replacement`: Java/Spring-specific behavior was replaced by the Python architecture.
- `No port needed`: not ported because the Java component or adapter was removed from the retained Python scope.
- `Support only`: Java test fixture/helper, not a behavior test.

| Java test class | Python coverage | Status | Notes |
| --- | --- | --- | --- |
| `eventsourced/JitterTicketEventSourcedApplicationTests.java` | `tests/integration/test_bootstrap.py`, `tests/web/test_event_viewer_routes.py`, live Compose smoke from `migration/progress.md` | Covered indirectly | Spring context wiring and sample projection choices are covered through Python bootstrap/routes, not a Spring-style context test. |
| `eventsourced/adapter/in/web/BaseMvcTest.java` | `tests/web/*` fixtures via direct `TestClient(create_app(...))` construction | Support only | Spring MockMvc support class; no behavior to port directly. |
| `eventsourced/adapter/in/web/ConcertsControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers `GET /concerts` HTML route and rendered content. |
| `eventsourced/adapter/in/web/ConcertsControllerTest.java` | `tests/web/test_page_routes.py`, `tests/web/test_api_routes.py` | Ported | Covers on-sale concert listing through page and JSON routes. |
| `eventsourced/adapter/in/web/CustomersControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers customer purchase confirmation route status/content. |
| `eventsourced/adapter/in/web/CustomersControllerTest.java` | `tests/web/test_page_routes.py` | Ported | Covers confirmation details after purchase flow. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers purchase page and form POST redirect. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerTest.java` | `tests/web/test_page_routes.py`, `tests/web/test_api_routes.py` | Ported | Covers purchase form redirect and JSON purchase endpoint. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers reschedule page and POST redirect. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerTest.java` | `tests/web/test_page_routes.py`, `tests/web/test_api_routes.py` | Ported | Covers form parsing, update behavior, and 404 API case. |
| `eventsourced/adapter/in/web/SalesControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers `GET /concert-sales` page. |
| `eventsourced/adapter/in/web/SalesControllerTest.java` | `tests/web/test_page_routes.py`, `tests/web/test_api_routes.py`, `tests/application/test_concert_sales_projector.py` | Ported | Covers rendered sales totals and projection totals. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerMvcTest.java` | `tests/web/test_page_routes.py` | Ported | Covers schedule page and POST redirect. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerTest.java` | `tests/web/test_page_routes.py`, `tests/web/test_api_routes.py`, `tests/application/test_commands_and_use_cases.py` | Ported | Covers form defaults/field names, success, and conflict handling. |
| `eventsourced/adapter/out/store/CsvReaderAppenderTest.java` | None | No port needed | CSV storage was not retained in the Python port. |
| `eventsourced/adapter/out/store/CsvStringsEventStoreTest.java` | None | No port needed | CSV event store was not retained; Java-compatible JSON parsing is covered elsewhere. |
| `eventsourced/adapter/out/store/EventDtoTest.java` | `tests/adapters/test_event_serialization.py` | Ported | Covers all event round-trips, Java FQCN aliases, nested IDs, and legacy time formats. |
| `eventsourced/adapter/out/store/jdbc/ConcertSalesProjectionRepositoryTest.java` | `tests/application/test_concert_sales_projector.py`, live Compose smoke from `migration/progress.md` | Covered indirectly | Postgres repository behavior is exercised through the mediator/API/live smoke path, but there is no dedicated repository pytest file. |
| `eventsourced/adapter/out/store/jdbc/DataJdbcContainerTest.java` | `tests/integration/test_postgres_event_store.py` setup | Support only | Java Testcontainers support class; Python uses testcontainers via integration test fixtures. |
| `eventsourced/adapter/out/store/jdbc/EventDboRepositoryTest.java` | `tests/integration/test_postgres_event_store.py` | Covered indirectly | SQL insert/read/order/filter behavior is tested through `PostgresEventStore`; no separate repository abstraction remains. |
| `eventsourced/adapter/out/store/jdbc/JdbcEventStoreTest.java` | `tests/integration/test_postgres_event_store.py` | Ported | Covers Postgres store save/find/reconstitution/all-events/customer-store behavior. |
| `eventsourced/application/AvailableConcertsProjectorTest.java` | `tests/application/test_available_concerts_projector.py` | Ported | Covers add/update/remove available concert projection behavior. |
| `eventsourced/application/BaseEventStoreTest.java` | `tests/application/test_event_store.py` | Ported | Covers subscription and desired-event filtering as part of event store contract. |
| `eventsourced/application/CheckpointTest.java` | `tests/application/test_event_store.py`, `tests/application/test_concert_sales_projector.py`, `tests/integration/test_postgres_event_store.py` | Covered indirectly | Checkpoint behavior is exercised through event reads/projections; no standalone checkpoint test file. |
| `eventsourced/application/ConcertSalesProjectionMediatorTest.java` | `tests/application/test_concert_sales_projector.py`, `tests/web/test_api_routes.py`, live Compose smoke from `migration/progress.md` | Covered indirectly | Mediator catch-up/subscription behavior is covered through projection/API/runtime paths, not all Java edge cases as standalone tests. |
| `eventsourced/application/ConcertSalesProjectorTest.java` | `tests/application/test_concert_sales_projector.py` | Ported | Covers sales totals, reschedule date update, and ignored orphan sales events. |
| `eventsourced/application/ConcertStartedProcessorTest.java` | `tests/application/test_processors.py`, `tests/integration/test_bootstrap.py` | Ported | Covers future/past scheduling, reschedule replacement, cancellation, command execution, and bootstrap wiring. |
| `eventsourced/application/EventHandlerTest.java` | None | Python design replacement | Java reflection-based event handler abstraction was not retained. Python uses explicit projector/consumer protocols. |
| `eventsourced/application/EventStoreTest.java` | `tests/application/test_event_store.py`, `tests/integration/test_postgres_event_store.py` | Ported | Covers in-memory and Postgres event store semantics. |
| `eventsourced/application/NewProjectionCoordinatorTest.java` | `tests/application/test_available_concerts_projector.py`, `tests/application/test_registered_customers_projector.py`, `tests/integration/test_bootstrap.py`, route/API tests | Covered indirectly | Coordinator catch-up/subscription behavior is covered via concrete projections and bootstrap; not every Java coordinator edge case has a direct test. |
| `eventsourced/application/NewRegisteredCustomersProjectorTest.java` | `tests/application/test_registered_customers_projector.py`, `tests/web/test_api_routes.py` | Covered indirectly | Core customer registration projection is tested; Java-specific delta flush/checkpoint cases are not all direct. |
| `eventsourced/application/ProjectionCoordinatorTest.java` | Concrete projection tests and bootstrap tests | Covered indirectly | Older Java coordinator behavior was collapsed into the current Python coordinator model. |
| `eventsourced/application/ProjectionPersistencePortTest.java` | Concrete in-memory persistence behavior through projection tests | Covered indirectly | No standalone persistence-port contract test; behavior is exercised by projection coordinators. |
| `eventsourced/application/PurchaseTicketsUseCaseTest.java` | `tests/application/test_commands_and_use_cases.py`, `tests/web/test_api_routes.py`, `tests/web/test_page_routes.py` | Ported | Covers two-aggregate purchase flow, event effects, and route behavior. |
| `eventsourced/application/RegisteredCustomersProjectorTest.java` | `tests/application/test_registered_customers_projector.py` | Ported | Covers `CustomerRegistered` projection state and delta. |
| `eventsourced/application/ScheduleParamsTest.java` | `tests/application/test_commands_and_use_cases.py`, `tests/web/test_api_routes.py`, `tests/web/test_page_routes.py` | Ported | Doors-time business validation is implemented in Python `ScheduleParams` and surfaced through API/form routes. |
| `eventsourced/application/ScheduledConcertsProjectorTest.java` | `tests/application/test_commands_and_use_cases.py`, `tests/web/test_api_routes.py` | Covered indirectly | Schedule conflict behavior is covered through command/API tests; no standalone scheduled-concert projector file. |
| `eventsourced/application/ScheduledConcertsTest.java` | `tests/application/test_commands_and_use_cases.py` | Covered indirectly | Date conflict detection is covered by schedule command rejection. |
| `eventsourced/domain/EventSourcedAggregateTest.java` | `tests/domain/test_concert.py`, `tests/domain/test_customer.py`, `tests/application/test_event_store.py` | Covered indirectly | Aggregate event application and committed-event clearing are exercised through domain/store behavior. |
| `eventsourced/domain/concert/ConcertCommandExecutorTest.java` | `tests/application/test_processors.py`, `tests/application/test_commands_and_use_cases.py` | Covered indirectly | Command wrapping is tested through scheduling and processor-driven `stop_ticket_sales`. |
| `eventsourced/domain/concert/ConcertTest.java` | `tests/domain/test_concert.py` | Ported | Covers scheduling, reconstitution, reschedule, sell tickets, and stop-sales domain behavior. |
| `eventsourced/domain/customer/CustomerTest.java` | `tests/domain/test_customer.py` | Ported | Covers registration, purchase event creation, ticket-order lookup, and reconstitution. |
| `eventviewer/adapter/in/web/EventViewTest.java` | `tests/web/test_event_viewer_models.py` | Ported | Covers event type display and event-specific fields excluding aggregate ID. |
| `eventviewer/adapter/in/web/EventViewerControllerMvcTest.java` | `tests/web/test_event_viewer_routes.py` | Ported | Covers projection choice, aggregate list, and event detail routes. |
| `eventviewer/adapter/in/web/EventViewerControllerTest.java` | `tests/web/test_event_viewer_routes.py`, `tests/web/test_event_viewer_models.py` | Ported | Covers projection choices, selected-event defaulting, event ordering, and selected projection state. |

## Summary

| Category | Count |
| --- | ---: |
| Java test classes audited | 45 |
| Java annotated test methods | 201 |
| Estimated Java JUnit invocations | 241 |
| Current Python pytest cases | 132 |
| Classes ported directly | 24 |
| Classes covered indirectly | 13 |
| Python design replacement | 1 |
| No port needed | 2 |
| Support only | 5 |

The current Python suite is still not a literal invocation-for-invocation port. The retained
behavioral tests have been ported to pytest or covered by Python design replacements. The
remaining no-port decisions are for removed Java/Spring infrastructure, removed CSV storage,
Java reflection dispatch, and Spring Data JDBC repository surfaces that do not exist in the
Python architecture.

## Method-Level Decisions

Each Java test method is listed below. Parameterized Java methods are listed once here; their
expanded invocation counts are shown in the method count table.

| Java test class | Java test methods | Decision | Pytest coverage / rationale |
| --- | --- | --- | --- |
| `eventsourced/JitterTicketEventSourcedApplicationTests.java` | `customerAndConcertEventStoresAreInjectedProperlyIntoProjectionChoicesInConfiguration` | Ported via Python bootstrap coverage | `tests/integration/test_bootstrap.py`, `tests/web/test_event_viewer_routes.py` verify container wiring and event-viewer projection choices. |
| `eventsourced/adapter/in/web/BaseMvcTest.java` | None | Support only | Spring MVC/Testcontainers fixture; no behavior test. |
| `eventsourced/adapter/in/web/ConcertsControllerMvcTest.java` | `getToConcertsViewEndpointReturns200` | Ported | `tests/web/test_page_routes.py::test_concerts_page_lists_on_sale_concerts`. |
| `eventsourced/adapter/in/web/ConcertsControllerTest.java` | `ticketableConcertsAddedToModel` | Ported | `tests/web/test_page_routes.py::test_concerts_page_lists_on_sale_concerts`, `tests/web/test_api_routes.py::test_schedule_get_and_purchase_ticket_flow`. |
| `eventsourced/adapter/in/web/CustomersControllerMvcTest.java` | `getToCustomerTicketPurchaseConfirmationReturns200Ok` | Ported | `tests/web/test_page_routes.py::test_purchase_form_redirects_to_confirmation_page`. |
| `eventsourced/adapter/in/web/CustomersControllerTest.java` | `viewIncludesPurchaseConfirmationDetails` | Ported | `tests/web/test_page_routes.py::test_purchase_form_redirects_to_confirmation_page`. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerMvcTest.java` | `getToPurchaseTicketViewEndpointReturns200Ok`<br>`postToPurchaseTicketEndpointRedirects` | Ported | `tests/web/test_page_routes.py::test_purchase_page_renders_ticket_order_form`, `tests/web/test_page_routes.py::test_purchase_form_redirects_to_confirmation_page`. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerTest.java` | `purchaseTicketsViewPutsConcertAndTicketOrderIntoModel`<br>`placeTicketOrderRedirectsToOrderConfirmationPage` | Ported | `tests/web/test_page_routes.py::test_purchase_page_renders_ticket_order_form`, `tests/web/test_page_routes.py::test_purchase_form_redirects_to_confirmation_page`, `tests/application/test_commands_and_use_cases.py::test_purchase_tickets_reduces_concert_ticket_count_and_adds_customer_order`. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerMvcTest.java` | `getToRescheduleEndpointReturns200Ok`<br>`postToRescheduleEndpointReturns3xxRedirect` | Ported | `tests/web/test_page_routes.py::test_reschedule_page_renders_form_and_post_updates_concert`. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerTest.java` | `rescheduleViewPopulatesModelWithRescheduleFormFromConcertId`<br>`postToRescheduleConcertDoesRescheduleAndRedirectsToRescheduledView`<br>`rescheduleFormFromConcertPrefillsPropertiesAsStrings`<br>`formConvertsStringsToLocalDateTimeAndLocalTime` | Ported | `tests/web/test_page_routes.py::test_reschedule_page_renders_form_and_post_updates_concert` verifies prefilled strings and POST conversion/update. |
| `eventsourced/adapter/in/web/SalesControllerMvcTest.java` | `getToSalesViewEndpointReturns200` | Ported | `tests/web/test_page_routes.py::test_concert_sales_page_renders_projection_totals`. |
| `eventsourced/adapter/in/web/SalesControllerTest.java` | `salesViewShowsSummaryOfSampleDataConcertSales` | Ported | `tests/web/test_page_routes.py::test_concert_sales_page_renders_projection_totals`, `tests/application/test_concert_sales_mediator.py`. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerMvcTest.java` | `getToScheduleEndpointReturns200Ok`<br>`postToRescheduleEndpointReturns3xxRedirect` | Ported | `tests/web/test_page_routes.py::test_schedule_page_renders_form_with_stable_field_names`, `tests/web/test_page_routes.py::test_schedule_form_posts_and_redirects_to_concerts`. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerTest.java` | `getShowScheduleFormLoadsDefaultForm`<br>`postScheduleNewConcertCreatesConcert`<br>`scheduleNewConcertThatConflictsWithExistingConcertRedirectsToForm`<br>`scheduleFormDataNotReplacedIfAlreadyExistsInModel` | Ported | `tests/web/test_page_routes.py::test_schedule_page_renders_form_with_stable_field_names`, `tests/web/test_page_routes.py::test_schedule_form_posts_and_redirects_to_concerts`, `tests/web/test_page_routes.py::test_schedule_form_invalid_doors_time_rerenders_with_error_and_form_data`, `tests/web/test_api_routes.py::test_schedule_conflict_returns_409`. |
| `eventsourced/adapter/out/store/CsvReaderAppenderTest.java` | `fileCreatedIfDoesNotExist`<br>`writtenAndAppendedLinesCanBeReadFromFile` | No port needed | CSV reader/appender storage was removed from the Python scope. |
| `eventsourced/adapter/out/store/CsvStringsEventStoreTest.java` | `saveStoresEventsAsCsvLines`<br>`saveThatAppendsToExistingCsvGeneratesCorrectGlobalEventSequence`<br>`eventsForAggregateReturnsCorrectEventInstances`<br>`findReconstitutesMatchingAggregateFromCsvLines`<br>`saveAndReconstituteEvents`<br>`eventDtoConvertedToAndFromCsvCorrectly` | No port needed for CSV adapter; serialization behavior ported | CSV event store removed. Java-compatible event JSON/alias behavior is covered in `tests/adapters/test_event_serialization.py`. |
| `eventsourced/adapter/out/store/EventDtoTest.java` | `allEventsAreTested`<br>`atLeastOneConcreteImplementationForEachEventInterface`<br>`uncommittedEventSerializedToJsonDoesNotContainEventSequence`<br>`eventRoundTripConversion`<br>`ensureDateAndTimeSerializedToJsonUsingIso8601` | Ported | `tests/adapters/test_event_serialization.py`. |
| `eventsourced/adapter/out/store/jdbc/ConcertSalesProjectionRepositoryTest.java` | `savedProjectionExists`<br>`savedProjectionUpdatesSetOfConcertSales` | Ported | `tests/integration/test_postgres_event_store.py::test_postgres_concert_sales_projection_persists_summary_and_checkpoint`, `tests/integration/test_postgres_event_store.py::test_postgres_concert_sales_projection_replaces_previous_summaries`. |
| `eventsourced/adapter/out/store/jdbc/DataJdbcContainerTest.java` | None | Support only | Spring/Testcontainers fixture; Python integration tests use pytest fixtures. |
| `eventsourced/adapter/out/store/jdbc/EventDboRepositoryTest.java` | `shouldSaveAndRetrieveSingleEvent`<br>`shouldFindEventsByAggregateRootId`<br>`shouldFindAllEventsByGlobalSequence`<br>`shouldFindEventsAfterGlobalSequence`<br>`shouldFindEventsByEventType`<br>`shouldGetMaxEventSequenceForAggregate`<br>`shouldReturnZeroForMaxEventSequenceWhenNoEvents`<br>`shouldHandleComplexJsonPayload`<br>`findEventsAfterOnlyReturnsEventsOfSpecifiedType` | No direct port needed; behavior covered through Postgres store | Spring Data JDBC repository surface was removed. Equivalent retained behavior is covered by `tests/integration/test_postgres_event_store.py` and `tests/adapters/test_event_serialization.py`. |
| `eventsourced/adapter/out/store/jdbc/JdbcEventStoreTest.java` | `onlyReturnEventsMatchingTypeOfEventStore`<br>`findByIdForNonExistingConcertReturnsEmptyOptional`<br>`findByIdReturnsSavedConcert`<br>`findByIdReturnsDifferentInstanceOfConcert`<br>`allEventsReturnsAllEventsForAllSavedAggregatesInGlobalEventSequenceOrder`<br>`allEventsAfterReturnsOnlySpecifiedEventTypes`<br>`noEventsReturnedForAllEventsAfterWhenEventStoreIsEmpty`<br>`oneEventReturnedForOneEventInStoreAskingForEventsAfterZero`<br>`oneOfTwoEventsReturnedFromStoreAskingForEventsAfterOne`<br>`noEventsReturnedForAllEventsAfterTheMaxEventSequence`<br>`emptyListReturnedForUnknownAggregateId`<br>`exactlyAllEventsForSpecifiedConcertAggregateAreReturned`<br>`lastGlobalEventSequenceSavedReturnedFromSave`<br>`lastGlobalEventSequenceSavedReturnedAfterMultipleSaves`<br>`eventStoreCanStoreCustomers`<br>`exactlyAllEventsForSpecifiedCustomerAggregateAreReturned` | Ported | `tests/integration/test_postgres_event_store.py`, `tests/application/test_event_store.py`. |
| `eventsourced/application/AvailableConcertsProjectorTest.java` | `projectReturnsEmptyNewStateWhenNoConcertsAreScheduled`<br>`projectReturnsConcertSummaryWhenConcertIsScheduled`<br>`projectReturnsRescheduledConcertSummaryWhenConcertIsRescheduled`<br>`projectRemovesProjectedAvailableConcertWhenTicketSalesStopped`<br>`projectIgnoresConcertScheduledAndTicketSalesStoppedInOneStream`<br>`projectShouldStillRemoveConcertIdAfterConcertRescheduledAndTicketSalesStopped` | Ported | `tests/application/test_available_concerts_projector.py`. |
| `eventsourced/application/BaseEventStoreTest.java` | `saveSendsEventsToMultipleSubscribedEventConsumers`<br>`subscribersOnlyReceivedDesiredEventTypes` | Ported | `tests/application/test_event_store.py`. |
| `eventsourced/application/CheckpointTest.java` | `initialCheckpointIsZero`<br>`checkpointWithValueOfOneOrMoreIsValid`<br>`checkpointWithValueLessThanOneAndNotInitialIsIllegal`<br>`checkpointWithValueOfZeroViaOfIsIllegal` | Ported | `tests/application/test_checkpoints.py`; Python `Checkpoint.of(0)` now raises and `Checkpoint.initial()` owns zero. |
| `eventsourced/application/ConcertSalesProjectionMediatorTest.java` | `noEventsInEventStoreReturnsEmptyProjectionWithNewlyCreatedMetadata`<br>`oneConcertScheduledAndNoTicketsPurchasedReturnsOneSalesSummaryWithZeroSales`<br>`oneConcertScheduledOneTicketPurchasedReturnsOneSalesSummaryWithTicketSales`<br>`noNewEventsReturnsPersistedProjection`<br>`projectionUsesPreviouslyPersistedDataWhenUpdated`<br>`newSalesProjectorSubscribesWithLastGlobalEventSequenceOfZero`<br>`subscribeWith9WhenLastGlobalSequenceInProjectionTableHas9`<br>`loadsProjectionOfSingleConcertScheduledEventFromRepository`<br>`newProjectionUpdatesProjectionDataAndCheckpoint`<br>`existingProjectionUpdatesProjectionDataAndCheckpoint`<br>`existingProjectionUnchangedWhenEmptyEventStreamHandled` | Ported | `tests/application/test_concert_sales_mediator.py`, `tests/integration/test_postgres_event_store.py`. |
| `eventsourced/application/ConcertSalesProjectorTest.java` | `noScheduledConcertsReturnsNoSalesSummaries`<br>`singleConcertScheduledOnly_ProjectsSingleRow`<br>`singleConcertScheduled_SingleTicketPurchase_ProjectsSingleRowWithTicketSales`<br>`multipleConcerts_MultipleTicketsSoldPerConcert_ProjectsRowPerConcert`<br>`singleConcertRescheduled_ProjectsUpdatedDate`<br>`updatesPreviouslyComputedProjectionWithNewEvents`<br>`lastEventSequenceSeenUnchangedWhenProcessingEmptyEventStream`<br>`ticketsSoldWhenConcertScheduledEventNotSeenIsIgnoredThenProjectionIsEmpty` | Ported | `tests/application/test_concert_sales_projector.py`, `tests/application/test_concert_sales_mediator.py`. |
| `eventsourced/application/ConcertStartedProcessorTest.java` | `newProcessorHasNoAlarms`<br>`scheduledAlarmWrapsCommandInRunnableForExecutorService`<br>`concertScheduledEventsAddsShowDateTimeAlarmsForEach`<br>`concertRescheduledUpdatesAlarmToNewShowDateTime`<br>`ignoreTicketsSoldEvents`<br>`ignoreConcertsScheduledInThePast`<br>`ignoreConcertsRescheduledInThePast`<br>`concertScheduledInThePastRescheduledInTheFutureResultsInSingleActiveAlarm`<br>`concertScheduledInFutureRescheduledToPastMustCancelAlarm`<br>`alarmCanceledWhenTicketSalesStopped` | Ported | `tests/application/test_processors.py`. |
| `eventsourced/application/EventHandlerTest.java` | `eventHandlerDetectsHandledEventTypes`<br>`eventHandlerInvokesHandleMethodsPerEventType`<br>`exceptionThrownIfHandleStreamContainsUnwantedEvents`<br>`exceptionThrownIfNoHandleEventMethodsImplemented` | No port needed | Java reflection-based event-handler abstraction was removed. Python uses explicit protocols and pattern matching. |
| `eventsourced/application/EventStoreTest.java` | `findByIdForNonExistingConcertReturnsEmptyOptional`<br>`findByIdReturnsSavedConcert`<br>`findByIdReturnsDifferentInstanceOfConcert`<br>`allEventsReturnsAllEventsForAllSavedAggregatesInGlobalEventSequenceOrder`<br>`allEventsAfterReturnsOnlySpecifiedEventTypes`<br>`noEventsReturnedForAllEventsAfterWhenEventStoreIsEmpty`<br>`oneEventReturnForOneEventInStoreAskingForEventsAfterZero`<br>`oneOfTwoEventsReturnedFromStoreAskingForEventsAfterOne`<br>`noEventsReturnedForAllEventsAfterTheMaxEventSequence`<br>`emptyListReturnedForUnknownAggregateId`<br>`exactlyAllEventsForSpecifiedConcertAggregateAreReturned`<br>`eventSequenceAssignedWhenReturnedFromSave`<br>`lastGlobalEventSequenceSavedReturnedAfterMultipleSaves`<br>`eventStoreCanStoreCustomers`<br>`exactlyAllEventsForSpecifiedCustomerAggregateAreReturned` | Ported for retained stores | `tests/application/test_event_store.py`, `tests/integration/test_postgres_event_store.py`. CSV parameter invocations are no-port because CSV storage was removed. |
| `eventsourced/application/NewProjectionCoordinatorTest.java` | `projectionIsEmptyWhenNoCustomersAreRegistered`<br>`projectionLoadsNonEmptySnapshotUponCreation`<br>`projectionPersistedAfterUpdatedViaHandlingSingleNewEvent`<br>`persistedProjectionUpdatedAfterHandlingMultipleNewEvents`<br>`projectorCatchesUpForExistingCustomerRegisteredEvents`<br>`projectorStateSameAfterCatchingUpForNoNewEvents`<br>`handleEmptyStreamPreservesPersistedCheckpoint`<br>`doesNotPersistIfNewProjectionWithCheckpointIsUnchanged`<br>`replayOfOldEventMustNotCauseCheckpointRegression`<br>`newlySavedCustomerEventsUpdatesProjector`<br>`projectionDoesNotDoAnyCatchUpWorkForEventsAlreadyProcessedInSnapshot`<br>`projectionPersistedAfterUpdatedAfterCatchUp` | Ported via Python coordinator | `tests/application/test_projection_coordinator.py`; Python has one coordinator model. |
| `eventsourced/application/NewRegisteredCustomersProjectorTest.java` | `emptyStateAndCheckpointUnchangedWhenNoEventsAreHandled`<br>`fromEmptyStateUpdatesStateAfterHandlingRegisteredCustomer`<br>`nonEmptyPreviousFullStateWithNewCustomerRegisteredReturnsFullStateAndDeltaWithNewRegistration`<br>`projectorRetainsMultipleUncommittedChangesUntilFlushed` | Ported / Python design replacement | Stateless projector cases are in `tests/application/test_registered_customers_projector.py`; stateful flush behavior is covered by `tests/application/test_projection_coordinator.py` because Python moved checkpoint flushing to the coordinator. |
| `eventsourced/application/ProjectionCoordinatorTest.java` | `projectionIsEmptyWhenNoCustomersAreRegistered`<br>`projectorCatchesUpForExistingCustomerRegisteredEvents`<br>`projectorStateSameAfterCatchingUpForNoNewEvents`<br>`handleEmptyStreamPreservesPersistedCheckpoint`<br>`doesNotPersistIfNewProjectionWithCheckpointIsUnchanged`<br>`inconsistentEventStreamsCauseCheckpointRegressionIfCachedCheckpointIsNotUpdated`<br>`newlySavedCustomerEventsUpdatesProjector`<br>`projectionLoadsNonEmptySnapshotUponCreation`<br>`projectionDoesNotApplyEventsAlreadyProcessedInSnapshot`<br>`projectionPersistedAfterUpdatedAfterCatchUp`<br>`projectionPersistedAfterUpdatedViaHandlingSingleNewEvent`<br>`persistedProjectionUpdatedAfterHandlingMultipleNewEvents` | Ported | `tests/application/test_projection_coordinator.py`. Java's disabled inconsistent-stream test is represented by `test_replaying_old_event_does_not_regress_checkpoint`. |
| `eventsourced/application/ProjectionPersistencePortTest.java` | `emptyPersistenceLoadsProjectorWithEmptyStateAndCheckpointAtInitial`<br>`savedDeltaWithEmptyDeltaBumpsCheckpoint`<br>`deltaWithNewDataSavedToEmptyPersistenceIsReturnedInProjector`<br>`savedDeltaIsMergedWithExistingState` | Ported via persistence/coordinator behavior | `tests/application/test_projection_coordinator.py`, `tests/application/test_available_concerts_projector.py`, `tests/application/test_registered_customers_projector.py`. |
| `eventsourced/application/PurchaseTicketsUseCaseTest.java` | `failureOfPurchaseTicketsReturnsEmptyOptional`<br>`purchaseTicketsReducesNumberOfConcertTicketsAvailableAndAddsTicketOrderToCustomer`<br>`ticketOrderIdsAreUniquePerPurchase` | Ported | `tests/application/test_commands_and_use_cases.py`. |
| `eventsourced/application/RegisteredCustomersProjectorTest.java` | `projectReturnsEmptyNewStateWhenNoCustomersAreRegistered`<br>`fromEmptyStateProjectReturnsStateWithDeltaWithRegisteredCustomer`<br>`nonEmptyProjectionNoNewEventsReturnsSameFullStateAndEmptyDelta`<br>`nonEmptyPreviousFullStateWithNewCustomerRegisteredReturnsFullStateAndDeltaWithNewRegistration` | Ported | `tests/application/test_registered_customers_projector.py`. |
| `eventsourced/application/ScheduleParamsTest.java` | `noExceptionThrownIfDoorsTimeIsInRangeOfShowTime`<br>`exceptionThrownIfDoorsTimeIsOutOfRangeOfShowTime` | Ported | `tests/application/test_commands_and_use_cases.py`, `tests/web/test_api_routes.py`, `tests/web/test_page_routes.py`. |
| `eventsourced/application/ScheduledConcertsProjectorTest.java` | `projectReturnsEmptyNewStateWhenNoConcertsAreScheduled`<br>`projectReturnsConcertSummaryWhenConcertIsScheduled`<br>`projectReturnsRescheduledConcertSummaryWhenConcertIsRescheduled` | Ported | `tests/application/test_scheduled_concerts_projector.py`. |
| `eventsourced/application/ScheduledConcertsTest.java` | `noConflictWhenScheduledConcertsIsEmpty`<br>`noConflictWhenScheduledConcertsOnOtherDates`<br>`conflictWhenScheduledConcertExistsForGivenDateTime` | Ported | `tests/application/test_scheduled_concerts_projector.py`, `tests/application/test_commands_and_use_cases.py`. |
| `eventsourced/domain/EventSourcedAggregateTest.java` | `eventsAreAppliedUponBeingEnqueued` | Ported | `tests/domain/test_aggregate.py`. |
| `eventsourced/domain/concert/ConcertCommandExecutorTest.java` | `stopTicketSalesCommandStoresNewEventInEventStore` | Ported | `tests/application/test_commands_and_use_cases.py::test_wrapped_stop_ticket_sales_command_stores_event`. |
| `eventsourced/domain/concert/ConcertTest.java` | `scheduleConcertGeneratesConcertScheduledEventWithId`<br>`rescheduleConcertGeneratesConcertRescheduled`<br>`purchaseTicketsGeneratesTicketsSold`<br>`stopTicketSalesGeneratesTicketSalesStopped`<br>`scheduleCommandCreatesConcertWithParams`<br>`scheduleCommandFailsIfConflictsWithExistingConcertShowDate`<br>`rescheduleCommandReschedulesConcertWhenExecutedWithParams`<br>`rescheduleCommandFailsForNewShowDateTimeConflictWithExistingConcert`<br>`concertScheduledUpdatesConcertDetailsWithId`<br>`concertRescheduledUpdatesShowAndDoorTimesOnly`<br>`ticketsSoldUpdatesAvailableTicketCount`<br>`ticketSalesStoppedDisablesTicketsOnSale` | Ported | `tests/domain/test_concert.py`, `tests/application/test_commands_and_use_cases.py`. |
| `eventsourced/domain/customer/CustomerTest.java` | `registerCustomerGeneratesCustomerRegistered`<br>`purchaseTicketsGeneratesTicketsPurchased`<br>`customerRegisteredUpdatesNameAndEmail`<br>`ticketsPurchasedAddsTicketOrder`<br>`ticketOrderForUnknownTicketIdIsEmptyOptional` | Ported | `tests/domain/test_customer.py`. |
| `eventviewer/adapter/in/web/EventViewTest.java` | `typeNameContainsClassSimpleName`<br>`fieldsContainsAllEventRecordComponentsExceptForAggregateId` | Ported | `tests/web/test_event_viewer_models.py`. |
| `eventviewer/adapter/in/web/EventViewerControllerMvcTest.java` | `getEventViewerProjectionChoicesReturns200Ok`<br>`getConcertListEndpointReturns200Ok`<br>`getConcertEventsEndpointReturns200Ok` | Ported | `tests/web/test_event_viewer_routes.py`. |
| `eventviewer/adapter/in/web/EventViewerControllerTest.java` | `listProjectionChoicesShowsAvailableProjections`<br>`listAggregatesReturnsCorrectViewNameAndAggregateNameInModel`<br>`listAggregatesAddsCorrectAttributesToModel`<br>`showConcertEventsReturnsCorrectViewNameAndModelContentsForMostRecentEvent`<br>`defaultSelectedEventForShowConcertIsMostRecentEvent`<br>`outOfRangeSelectedEventsAreClampedToMostRecentEvent`<br>`selectedEventForShowConcertShowsStateAsOfSelectedEventWithAllEventsDisplayed` | Ported | `tests/web/test_event_viewer_routes.py`, `tests/web/test_event_viewer_models.py`. |

## Method Count Table

| Java test class | Java test methods | Estimated JUnit invocations |
| --- | ---: | ---: |
| `eventsourced/JitterTicketEventSourcedApplicationTests.java` | 1 | 1 |
| `eventsourced/adapter/in/web/BaseMvcTest.java` | 0 | 0 |
| `eventsourced/adapter/in/web/ConcertsControllerMvcTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/ConcertsControllerTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/CustomersControllerMvcTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/CustomersControllerTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerMvcTest.java` | 2 | 2 |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerTest.java` | 2 | 2 |
| `eventsourced/adapter/in/web/RescheduleConcertControllerMvcTest.java` | 2 | 2 |
| `eventsourced/adapter/in/web/RescheduleConcertControllerTest.java` | 4 | 4 |
| `eventsourced/adapter/in/web/SalesControllerMvcTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/SalesControllerTest.java` | 1 | 1 |
| `eventsourced/adapter/in/web/ScheduleConcertControllerMvcTest.java` | 2 | 2 |
| `eventsourced/adapter/in/web/ScheduleConcertControllerTest.java` | 4 | 4 |
| `eventsourced/adapter/out/store/CsvReaderAppenderTest.java` | 2 | 2 |
| `eventsourced/adapter/out/store/CsvStringsEventStoreTest.java` | 6 | 6 |
| `eventsourced/adapter/out/store/EventDtoTest.java` | 5 | 12 |
| `eventsourced/adapter/out/store/jdbc/ConcertSalesProjectionRepositoryTest.java` | 2 | 2 |
| `eventsourced/adapter/out/store/jdbc/DataJdbcContainerTest.java` | 0 | 0 |
| `eventsourced/adapter/out/store/jdbc/EventDboRepositoryTest.java` | 9 | 9 |
| `eventsourced/adapter/out/store/jdbc/JdbcEventStoreTest.java` | 16 | 16 |
| `eventsourced/application/AvailableConcertsProjectorTest.java` | 6 | 6 |
| `eventsourced/application/BaseEventStoreTest.java` | 2 | 2 |
| `eventsourced/application/CheckpointTest.java` | 4 | 4 |
| `eventsourced/application/ConcertSalesProjectionMediatorTest.java` | 11 | 11 |
| `eventsourced/application/ConcertSalesProjectorTest.java` | 8 | 8 |
| `eventsourced/application/ConcertStartedProcessorTest.java` | 10 | 10 |
| `eventsourced/application/EventHandlerTest.java` | 4 | 4 |
| `eventsourced/application/EventStoreTest.java` | 15 | 41 |
| `eventsourced/application/NewProjectionCoordinatorTest.java` | 12 | 12 |
| `eventsourced/application/NewRegisteredCustomersProjectorTest.java` | 4 | 4 |
| `eventsourced/application/ProjectionCoordinatorTest.java` | 12 | 12 |
| `eventsourced/application/ProjectionPersistencePortTest.java` | 4 | 4 |
| `eventsourced/application/PurchaseTicketsUseCaseTest.java` | 3 | 3 |
| `eventsourced/application/RegisteredCustomersProjectorTest.java` | 4 | 4 |
| `eventsourced/application/ScheduleParamsTest.java` | 2 | 7 |
| `eventsourced/application/ScheduledConcertsProjectorTest.java` | 3 | 3 |
| `eventsourced/application/ScheduledConcertsTest.java` | 3 | 3 |
| `eventsourced/domain/EventSourcedAggregateTest.java` | 1 | 1 |
| `eventsourced/domain/concert/ConcertCommandExecutorTest.java` | 1 | 1 |
| `eventsourced/domain/concert/ConcertTest.java` | 12 | 12 |
| `eventsourced/domain/customer/CustomerTest.java` | 5 | 5 |
| `eventviewer/adapter/in/web/EventViewTest.java` | 2 | 2 |
| `eventviewer/adapter/in/web/EventViewerControllerMvcTest.java` | 3 | 3 |
| `eventviewer/adapter/in/web/EventViewerControllerTest.java` | 7 | 9 |
