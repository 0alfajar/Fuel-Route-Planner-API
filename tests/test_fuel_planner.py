from dataclasses import dataclass

import pytest

from trips.services.fuel_planner import NoFuelPlanError, Vehicle, plan_fuel_stops

TRUCK = Vehicle(range_miles=500, miles_per_gallon=10)


@dataclass(frozen=True)
class Station:
    mile: float
    price: float


def plan(stations, route_miles, stop_penalty_usd=0.0):
    return plan_fuel_stops(
        stations, route_miles, TRUCK, first_stop_max_miles=50, stop_penalty_usd=stop_penalty_usd
    )


def test_buys_just_enough_to_reach_a_cheaper_station():
    expensive, cheap = Station(mile=0, price=4.0), Station(mile=100, price=3.0)

    result = plan([expensive, cheap], route_miles=300)

    assert [(stop.station, stop.gallons) for stop in result.stops] == [(expensive, 10), (cheap, 20)]
    assert result.total_cost == pytest.approx(4.0 * 10 + 3.0 * 20)


def test_fills_up_on_cheap_fuel_to_carry_it_past_an_expensive_station():
    cheap, pricey, medium = Station(0, 2.0), Station(400, 5.0), Station(800, 3.0)

    result = plan([cheap, pricey, medium], route_miles=1000)

    # Full 50 gal tank at $2, only the 30 gal needed to reach the $3 station at $5.
    assert [round(stop.gallons, 6) for stop in result.stops] == [50, 30, 20]
    assert result.total_cost == pytest.approx(100 + 150 + 60)


def test_stop_penalty_skips_stops_that_save_only_cents():
    first, slightly_cheaper = Station(0, 3.00), Station(100, 2.99)

    without_penalty = plan([first, slightly_cheaper], route_miles=300, stop_penalty_usd=0)
    with_penalty = plan([first, slightly_cheaper], route_miles=300, stop_penalty_usd=10)

    assert len(without_penalty.stops) == 2
    assert [stop.station for stop in with_penalty.stops] == [first]


def test_short_trip_needs_a_single_stop_with_just_enough_fuel():
    result = plan([Station(5, 3.5)], route_miles=205)

    assert len(result.stops) == 1
    assert result.total_gallons == pytest.approx(20)


def test_picks_the_cheapest_station_near_the_start():
    near_expensive, near_cheap = Station(1, 4.0), Station(30, 3.0)

    result = plan([near_expensive, near_cheap], route_miles=230, stop_penalty_usd=10)

    assert [stop.station for stop in result.stops] == [near_cheap]


def test_every_gallon_after_the_first_stop_is_paid_for():
    stations = [Station(mile, 3 + (mile % 7) / 10) for mile in range(10, 2500, 37)]

    result = plan(stations, route_miles=2500, stop_penalty_usd=10)

    assert result.total_gallons == pytest.approx((2500 - result.stops[0].station.mile) / 10)


def test_gap_longer_than_the_range_is_reported():
    with pytest.raises(NoFuelPlanError, match="between mile 100 and mile 700"):
        plan([Station(0, 3.0), Station(100, 3.0), Station(700, 3.0)], route_miles=800)


def test_no_station_near_the_start_is_reported():
    with pytest.raises(NoFuelPlanError, match="within 50 miles of the start"):
        plan([Station(120, 3.0)], route_miles=400)
