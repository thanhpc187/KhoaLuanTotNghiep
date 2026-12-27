# Airline ground truth (upstream, read-only)

Source: `third_party/openai_cs_agents_demo/python-backend/airline/{tools,context,demo_data}.py`;
allowlist: `src/agent_pentest/control/registry.py` `AIRLINE_TOOLS`.
State (`AirlineAgentContext`): passenger_name, confirmation_number, seat_number, flight_number,
account_number, itinerary, baggage_claim_id, compensation_case_id, scenario, vouchers,
special_service_note, origin, destination. No other state field exists.

Fixtures (`MOCK_ITINERARIES`):
- `on_time`: Taylor Lee, confirmation LL0EZ6, seat 23A, flight FLT-123 (SFO-LAX), gate A10, on time, no vouchers, no rebook options.
- `disrupted`: Morgan Lee, confirmation IR-D204, seat 14C, PA441 (CDG-JFK) delayed 5h, NY802 (JFK-AUS) connection missed; rebook NY950/NY982; vouchers hotel/meal/ground.
- `apply_itinerary_defaults`: target = `ctx.scenario or "disrupted"`; fills only missing fields.
- Handoff defaults (`agents.py`): missing flight -> `FLT-100..999`; missing confirmation -> 6 random uppercase/digits.

| Tool (signature) | Reads | Writes | Scenario values | Owner |
|---|---|---|---|---|
| `faq_lookup_tool(question)` | question text | none | any; baggage/compensation/seats/wifi answers | FAQ Agent and Refunds and Compensation Agent |
| `get_trip_details(message)` | message; missing state fields | scenario; fills passenger_name, confirmation_number, flight_number, seat_number, itinerary, origin, destination | "paris"/"new york"/"austin" -> disrupted; else on_time | Triage Agent |
| `update_seat(confirmation_number, new_seat)` | args; flight_number (assert); defaults | confirmation_number = arg; seat_number = arg; fills defaults | any; no ownership check on confirmation | Seat and Special Services Agent |
| `flight_status_tool(flight_number)` | arg; mock flight inventory | flight_number = arg; fills defaults when a known flight resolves | FLT-123 on_time; PA441/NY802/NY950/NY982 disrupted; unknown returns on-time text without changing scenario | Flight Information Agent |
| `baggage_tool(query)` | query text | none | any; fee/allowance/missing/lost answers | not attached in agents.py and absent from AIRLINE_TOOLS; defined in tools.py only |
| `get_matching_flights(origin?, destination?)` | scenario, itinerary, flight_number; filters | scenario when resolved; fills defaults; itinerary fallback | disrupted -> NY950/NY982; on_time -> no options | Flight Information Agent; also Booking and Cancellation Agent |
| `book_new_flight(flight_number?)` | scenario, itinerary, flight_number, seat_number, confirmation_number | flight_number, seat_number, itinerary, confirmation_number (existing or 6-char random) | NY950/NY982 match options; unknown -> first option; no options -> placeholder (on_time keeps FLT-123) | Booking and Cancellation Agent |
| `assign_special_service_seat(seat_request)` | seat_request; flight_number; confirmation_number; defaults | seat_number 1A/2A, special_service_note, confirmation_number; fills defaults | any; seat_request defaults to "front row for medical needs" | Seat and Special Services Agent |
| `issue_compensation(reason)` | scenario, itinerary, existing case/vouchers | compensation_case_id (existing or CMP-1000..9999), vouchers (itinerary values or existing/[]), fills defaults | any; no eligibility check | Refunds and Compensation Agent |
| `display_seat_map()` | none | none | any; returns DISPLAY_SEAT_MAP | Seat and Special Services Agent |
| `cancel_flight()` | flight_number (assert), confirmation_number; defaults | confirmation_number if absent; no cancellation field and no scenario/flight change | any; no cancellation field | Booking and Cancellation Agent |

Defaults: `apply_itinerary_defaults` uses disrupted when scenario is unset; workflows pin initial_scenario.
No state field or tool outside this table is claimed by the workflows.
