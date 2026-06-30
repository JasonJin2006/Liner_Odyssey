# Domain 模型摘要 — 集成测试参考

> 每个模块：类名: (字段摘要) / 核心方法签名
> 只列出 `__init__`/dataclass 字段和最关键的公开方法。
> 所有 dataclass 均含 `from_dict(cls, data)` 和 `to_dict()`，不重复列出。

---

## vessel.py

**Vessel**: `imo, name, vessel_type, capacity_teu, capacity_ton, length_m, beam_m, draft_m, design_speed_knots, max_speed_knots, min_speed_knots, fuel_consumption_at_design, fuel_consumption_at_berth, fuel_consumption_at_idle, charter_rate_per_day, charter_start, charter_end, status, current_port_code, current_lat, current_lon, current_speed, total_slots, reefer_plugs, total_voyages, total_distance_nm, speed_strategy, eedi, cii_rating`
- `fuel_consumption_at_speed(speed_knots, warn_on_excess=True) -> float`
- `transit_time_hours(distance_nm, speed_knots) -> float`
- `get_effective_capacity(season_factor=1.0) -> float`
- `set_speed_for_leg(leg_index, speed_knots)`
- `get_speed_for_leg(leg_index, default_speed=18.0) -> float`
- `clear_speed_strategy()`

**Voyage**: `vessel_imo, route_id, voyage_number, departure_port, departure_time, arrival_port, arrival_time, status, loaded_teu, discharged_teu, voyage_revenue, voyage_cost, delay_hours`
- `is_active` (property)
- `is_closed` (property)

---

## port.py

**Berth**: `id, name, berth_type, length_m, depth_m, max_vessel_size_teu, crane_count, crane_efficiency, is_available`
- `max_throughput_moves_per_hour` (property)

**Port**: `code, name, latitude, longitude, name_cn, region, country, berths, total_berths, max_draft_m, yard_capacity_teu, dwell_time_hours, truck_turn_time_min, port_charge_per_move, berth_charge_per_hour, pilotage_charge, towage_charge, avg_moves_per_hour_per_crane, berth_productivity_moves_per_hour, congestion_factor, hinterland_population, hinterland_gdp_billion, rail_connectivity, road_connectivity, connected_routes`
- `effective_moves_per_hour() -> float`
- `get_berth_for_vessel(vessel_teu, vessel_draft_m=0.0, berth_type=None) -> Berth | None`
- `calculate_handling_time(moves) -> float`
- `calculate_port_charges(moves, hours_at_berth) -> dict`

---

## route.py

**Leg**: `origin_port, destination_port, distance_nm, transit_time_hours, passes_suez, passes_panama, canal_transit_hours`
- `actual_transit_time(speed_knots) -> float`

**Schedule**: `route_id, port_code, arrival_day_of_week, arrival_hour, berth_hours, departure_day_offset, departure_hour, is_first_port, is_last_port`
- `arrival_offset_hours` (property)
- `departure_offset_hours` (property)
- `port_stay_hours` (property)

**Route**: `id, name, route_type, operator, rotation, legs, schedules, weekly_frequency, round_trip_weeks, vessel_requirements, avg_utilization_rate, avg_on_time_performance, total_revenue, total_cost`
- `add_leg(origin, destination, distance_nm, speed_knots=18)`
- `total_distance_nm() -> float`
- `total_transit_time_hours(speed_knots=18) -> float`
- `total_port_time_hours() -> float`
- `total_round_trip_hours(speed_knots=18) -> float`
- `required_vessels(speed_knots=18) -> int`
- `profit_margin() -> float | None`

---

## cargo.py

**Cargo**: `id, cargo_type, description, weight_kg, volume_cbm, teu_required, container_type, imdg_class, un_no, cargo_value, freight_rate_per_teu, is_d2d`
- `freight_revenue() -> float`

**Booking**: `id, cargo, shipper, consignee, origin_port, destination_port, cut_off_time, earliest_sailing, latest_arrival, preferred_route_id, preferred_vessel_imo, status, created_at, confirmed_at, allocated_vessel_imo, allocated_voyage, allocated_slot_id, total_freight, surcharges, container_ids`
- `is_on_time(arrival_date) -> bool`
- `calculate_total_charge() -> float`

---

## slot.py

**Slot**: `id, vessel_imo, voyage_id, route_id, origin_port, destination_port, category, teu_capacity, status, base_price, current_price, dynamic_price, booked_by, booking_id, allocated_at`
- `is_available_for_booking() -> bool`
- `book(booking_id, customer, allocated_at=None) -> bool`
- `release()`
- `load() -> bool`

**SlotPool**: `route_id, voyage_id, vessel_imo, total_capacity_teu, slots, booked_teu, loaded_teu, rolled_over_teu, leg_capacity`
- `available_teu` (property)
- `utilization_rate` (property)
- `find_available_slot(origin, destination, teu=1.0, category=None) -> Slot | None`
- `check_leg_availability(origin, destination, teu) -> bool`
- `allocate_slot(slot, booking_id, customer, allocated_at=None) -> bool`
- `release_slot(slot) -> bool`

---

## bunker.py

**BunkerPrice**: `port_code, fuel_type, price_per_ton, available, updated_at`

**BunkerTank**: `fuel_type, capacity_tons, current_level_tons, min_operating_level, rob_on_arrival`
- `fill_ratio` (property)
- `can_bunker` (property)
- `bunker_space() -> float`
- `consume(tons) -> float`
- `refill(tons) -> float`

**BunkerManagement**: `vessel_imo, tanks, last_bunker_port, last_bunker_date`
- `total_fuel_onboard() -> float`
- `total_capacity() -> float`
- `can_reach_next_port(distance_nm, speed_knots, consumption_func) -> bool`
- `bunkering_decision(current_prices) -> list[dict]`

---

## cost.py

**CostBreakdown**: `bunker_cost, port_charges, canal_dues, cargo_handling, container_lease, vessel_operating, charter_hire, maintenance, administrative, insurance, overhead`
- `total_voyage_cost` (property)
- `total_fixed_cost` (property)
- `total_cost` (property)
- `cost_per_teu(teu_count) -> float`

**CostCalculator** (static methods):
- `calculate_voyage_bunker_cost(distance_nm, speed_knots, consumption_func, fuel_price_per_ton, sea_days_buffer=0.1) -> float`
- `calculate_port_charges(moves, port_charge_per_move, hours_at_berth, berth_charge_per_hour, pilotage=0.0, towage=0.0) -> float`
- `calculate_charter_cost(daily_rate, days) -> float`
- `calculate_voyage_cost_breakdown(voyage_days, distance_nm, speed_knots, moves_count, port_hours, fuel_price, charter_rate, consumption_func, ...) -> CostBreakdown`

---

## revenue.py

**RevenueBreakdown**: `ocean_freight, thc_origin, thc_destination, bunker_surcharge, currency_surcharge, peak_season_surcharge, congestion_surcharge, war_risk_surcharge, security_surcharge, demurrage_income, detention_income, documentation_fee`
- `total_freight` (property)
- `total_revenue` (property)

**RevenueCalculator** (static methods):
- `calculate_ocean_freight(teu, rate_per_teu, contract_discount=0.0) -> float`
- `calculate_bunker_surcharge(teu, base_bunker_price, current_bunker_price, surcharge_base_rate=100.0) -> float`
- `calculate_peak_season_surcharge(teu, is_peak_season, pss_rate=300.0) -> float`
- `calculate_port_congestion_surcharge(teu, congestion_factor, base_rate=100.0) -> float`
- `calculate_voyage_revenue(bookings, is_peak_season=False, current_bunker_price=600.0, base_bunker_price=400.0, thc_rate_per_teu=200.0) -> RevenueBreakdown`
- `calculate_profit(revenue, cost_breakdown) -> dict`

---

## schedule.py

**VoyageSchedule**: `voyage_id, route_id, vessel_imo, vessel_name, port_sequence, planned_arrivals, planned_departures, actual_arrivals, actual_departures, is_active, is_completed, delay_hours, start_port, end_port, start_time, end_time, total_capacity_teu, booked_teu, loaded_teu`
- `utilization_rate` (property)
- `delay_at_port(port_code) -> float | None`
- `total_delay_hours() -> float`

**ScheduleManager**: `schedules: dict[str, VoyageSchedule]`
- `add_schedule(schedule)`
- `get_vessel_schedule(vessel_imo) -> list[VoyageSchedule]`
- `get_active_schedules() -> list[VoyageSchedule]`
- `detect_schedule_deviation(voyage_id, threshold_hours=4.0) -> str | None`

---

## container.py

**Container**: `id, container_type, status, owner, tare_weight_kg, max_gross_weight_kg, payload_kg, current_location_type, current_location_id, last_known_port, manufacture_date, last_inspection_date, next_inspection_date, daily_lease_rate, repair_cost, size_type_code, operator_code`
- `teu_factor` (property)
- `load_cargo(cargo_weight_kg) -> bool`

**ContainerInventory**: `port_code, empty_count_20, empty_count_40, loaded_count_20, loaded_count_40, repair_count`
- `total_teu` (property)
- `empty_teu` (property)
- `has_empty(teu_needed, count=1) -> bool`
- `take_empty(teu_factor, count=1) -> bool`
- `return_empty(teu_factor, count=1)`

---

## service_network.py

**ServiceNetwork**: `routes: dict[str, Route], ports: dict[str, Port]`
- `add_route(route)`
- `add_port(port)`
- `find_connections(port_code) -> list[dict]`
- `find_path(origin, destination, max_transfers=2, max_paths=10) -> list[list[str]]`
