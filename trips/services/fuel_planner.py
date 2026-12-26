"""Choose where to buy fuel, and how much, so the trip is cheap *and* practical.

Pure Python, no Django: easy to read and to unit test. Planning happens in two steps:

1. Which stations to stop at (``_choose_stops``)
   A shortest-path search where every station is a node. Driving from stop A
   to stop B costs the fuel for that stretch at A's price, plus a small
   penalty for making a stop at all. The penalty is what stops the plan from
   pulling over just to save a few cents.

2. How many gallons to buy at each stop (``_buy_fuel``)
   The classic greedy rule for the "gas station problem", optimal for a fixed
   list of stops:
   - if a cheaper stop is within range, buy just enough to get there;
   - otherwise fill the tank, because this is the cheapest fuel for a while.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Protocol


class NoFuelPlanError(Exception):
    """The route has a stretch without stations that is longer than the vehicle's range."""


class Station(Protocol):
    @property
    def mile(self) -> float: ...  # distance from the start of the route

    @property
    def price(self) -> float: ...  # USD per gallon


@dataclass(frozen=True)
class Vehicle:
    range_miles: float
    miles_per_gallon: float

    @property
    def tank_gallons(self) -> float:
        return self.range_miles / self.miles_per_gallon

    def gallons_for(self, miles: float) -> float:
        return miles / self.miles_per_gallon


@dataclass(frozen=True)
class FuelStop:
    station: Station
    gallons: float
    cost: float


@dataclass(frozen=True)
class FuelPlan:
    stops: list[FuelStop]
    total_gallons: float
    total_cost: float


def plan_fuel_stops(
    stations: Sequence[Station],
    route_miles: float,
    vehicle: Vehicle,
    first_stop_max_miles: float,
    stop_penalty_usd: float,
) -> FuelPlan:
    """Plan fuel stops for a truck that starts with a (nearly) empty tank.

    ``stations`` must be sorted by ``mile``. The truck only has enough fuel to
    reach a station within ``first_stop_max_miles``; every other gallon is
    bought along the way.
    """
    candidates = [s for s in stations if s.mile < route_miles]
    chosen = _choose_stops(candidates, route_miles, vehicle, first_stop_max_miles, stop_penalty_usd)
    stops = _buy_fuel(chosen, route_miles, vehicle)
    return FuelPlan(
        stops=stops,
        total_gallons=sum(stop.gallons for stop in stops),
        total_cost=sum(stop.cost for stop in stops),
    )


def _choose_stops(
    stations: list[Station],
    route_miles: float,
    vehicle: Vehicle,
    first_stop_max_miles: float,
    stop_penalty_usd: float,
) -> list[Station]:
    """Cheapest chain of stops from start to destination (shortest path on a DAG).

    ``best[j]`` is the lowest cost to arrive at point ``j``; points are the
    stations in route order, followed by the destination.
    """
    miles = [s.mile for s in stations] + [route_miles]  # the last point is the destination
    destination = len(miles) - 1
    best = [math.inf] * len(miles)
    came_from: list[int | None] = [None] * len(miles)

    for j in range(len(miles)):
        # The truck can reach any station near the start on what is left in the tank.
        if j != destination and miles[j] <= first_stop_max_miles:
            best[j] = 0.0
        # Or it arrives from an earlier stop, having bought the fuel for this stretch there.
        for i in range(j - 1, -1, -1):
            leg = miles[j] - miles[i]
            if leg > vehicle.range_miles:
                break  # stations are sorted, so earlier ones are even further away
            cost = best[i] + stations[i].price * vehicle.gallons_for(leg) + stop_penalty_usd
            if cost < best[j]:
                best[j], came_from[j] = cost, i

    if math.isinf(best[destination]):
        raise NoFuelPlanError(_explain_gap(miles, vehicle, first_stop_max_miles))

    chain, position = [], came_from[destination]
    while position is not None:
        chain.append(stations[position])
        position = came_from[position]
    return chain[::-1]


def _buy_fuel(stops: list[Station], route_miles: float, vehicle: Vehicle) -> list[FuelStop]:
    """Greedy purchase plan along a fixed list of stops, starting with an empty tank."""
    miles = [s.mile for s in stops] + [route_miles]
    prices = [s.price for s in stops] + [0.0]  # arriving costs nothing: never carry extra fuel
    fuel = 0.0
    purchases = []

    for i, station in enumerate(stops):
        in_range = [j for j in range(i + 1, len(miles)) if miles[j] - miles[i] <= vehicle.range_miles]
        cheaper = next((j for j in in_range if prices[j] < prices[i]), None)
        if cheaper is not None:
            gallons = max(0.0, vehicle.gallons_for(miles[cheaper] - miles[i]) - fuel)
        else:
            gallons = vehicle.tank_gallons - fuel

        if gallons > 1e-9:
            purchases.append(FuelStop(station=station, gallons=gallons, cost=gallons * station.price))
        fuel = max(0.0, fuel + gallons - vehicle.gallons_for(miles[i + 1] - miles[i]))

    return purchases


def _explain_gap(miles: list[float], vehicle: Vehicle, first_stop_max_miles: float) -> str:
    if len(miles) == 1 or miles[0] > first_stop_max_miles:
        return f"No fuel station within {first_stop_max_miles:.0f} miles of the start."
    for previous, current in pairwise(miles):
        if current - previous > vehicle.range_miles:
            return (
                f"No fuel station between mile {previous:.0f} and mile {current:.0f}, "
                f"which is more than the vehicle's {vehicle.range_miles:.0f}-mile range."
            )
    return "No feasible fuel plan for this route."
