# Fuel Route Planner API

A Django REST API that estimates fuel stops and fuel cost for road trips in the contiguous United States. It resolves city names offline using U.S. Census data and uses OSRM for road routing. Results include a GeoJSON map and an interactive Leaflet view.

![Fuel Route Planner showing the Chicago to Denver route with three demo fuel stops](docs/images/chicago-denver-demo.png)

*Chicago to Denver with synthetic station data. Basemap © 2026 Esri and its licensors. [Map attribution](https://doc.esri.com/en/arcgis-online/latest/reference/static-maps.html).*

## Quick start

The repository includes synthetic fuel-station data for the **Chicago, IL → Denver, CO** demo. Station names and prices in that dataset are illustrative.

### Run with Docker

Set a unique secret for your local instance. From the project directory, run the commands for your shell.

**Bash**

```bash
export DJANGO_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose up --build
```

**PowerShell**

```powershell
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build
```

Open [localhost:8000](http://localhost:8000) and enter `Chicago, IL` and `Denver, CO`. The image initializes SQLite with the bundled place and demo station data. Compose binds the service to localhost.

### Run locally

Requires Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python manage.py migrate
python manage.py import_places
python manage.py import_fuel_stations --path data/fuel_prices.example.csv
python manage.py runserver
```

In PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`.

## API

`GET /api/v1/route/`

| Parameter | Required | Description |
| --- | --- | --- |
| `start` | Yes | Origin as `City, ST` or `latitude,longitude` |
| `finish` | Yes | Destination in the same format |
| `format` | No | `json` (default), `html` (interactive map), or `api` (browsable API) |

```bash
curl --get 'http://localhost:8000/api/v1/route/' \
  --data-urlencode 'start=Chicago, IL' \
  --data-urlencode 'finish=Denver, CO'
```

Open the [demo route on the interactive map](http://localhost:8000/api/v1/route/?start=Chicago%2C%20IL&finish=Denver%2C%20CO&format=html) or import the [Postman collection](docs/postman_collection.json).

A successful JSON response includes the resolved endpoints, route distance and duration, estimated fuel cost and volume, an ordered list of fuel stops, and a GeoJSON feature collection.

| Status | Meaning |
| --- | --- |
| `400` | A required location is missing or invalid |
| `422` | The station data cannot support a feasible fuel plan for the route |
| `429` | The API request limit was reached |
| `502` | The routing service is unavailable or could not provide a route |

## Station data

The bundled place coordinates come from the [2024 U.S. Census Gazetteer Files](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.2024.html). To plan routes beyond the demo corridor, import a station CSV you are authorized to use. Use the header shown in [the example CSV](data/fuel_prices.example.csv) and enter retail prices in USD per gallon.

```bash
python manage.py import_fuel_stations --path /path/to/fuel-prices.csv
```

For an existing Compose container, copy the CSV into the container and run the import there.

```bash
docker compose cp /path/to/fuel-prices.csv api:/tmp/fuel-prices.csv
docker compose exec api python manage.py import_fuel_stations --path /tmp/fuel-prices.csv
docker compose restart api
```

The import replaces the station table. Restart the application after importing so workers reload their station data. The Compose container keeps imported data in its local SQLite database until the container is replaced.

## Planning assumptions

- The default vehicle has a 500-mile range and uses one gallon per 10 miles. It starts with enough fuel to reach its first stop within 50 miles.
- Stations are located at city centers. The planner considers stations within 10 miles of the route and estimates fuel use from route mileage.
- The stop-selection algorithm balances fuel cost against a configurable per-stop penalty. That approach produces a cost estimate and can miss the lowest-cost plan.
- OSRM supplies the driving route. The application caches route responses by coordinates.

## Configuration

Set environment variables in the process running Django. See [`.env.example`](.env.example) for examples.

| Variable | Default | Purpose |
| --- | --- | --- |
| `VEHICLE_RANGE_MILES` | `500` | Range on a full tank |
| `VEHICLE_MPG` | `10` | Fuel efficiency |
| `FIRST_STOP_MAX_MILES` | `50` | Maximum distance to the first stop |
| `ROUTE_CORRIDOR_MILES` | `10` | Maximum distance from the route for a candidate station |
| `STOP_PENALTY_USD` | `10` | Penalty applied when comparing plans with different stop counts |
| `OSRM_BASE_URL` | `https://routing.openstreetmap.de/routed-car` | OSRM server |
| `OSRM_TIMEOUT_SECONDS` | `15` | Routing request timeout |
| `API_THROTTLE_RATE` | `60/min` | Anonymous request limit |
| `DJANGO_SECRET_KEY` | Required when debug is off | Django signing key |

## Development checks

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python manage.py check
```

The test suite mocks OSRM and uses its own database and cache.
