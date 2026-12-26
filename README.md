<a id="readme-top"></a>

<div align="center">
  <h1>Fuel Route Planner API</h1>
  <p>Estimate fuel stops, gallons, and cost for U.S. road trips.</p>
  <p>
    <a href="#getting-started">Quick Start</a> ·
    <a href="#api">API Reference</a> ·
    <a href="https://github.com/0alfajar/Fuel-Route-Planner-API/issues/new">Open an Issue</a>
  </p>
</div>

<details>
  <summary>Table of Contents</summary>

- [About the Project](#about-the-project)
  - [Built With](#built-with)
- [Getting Started](#getting-started)
- [Usage](#usage)
  - [API](#api)
  - [Station Data](#station-data)
  - [Planning Assumptions](#planning-assumptions)
  - [Configuration](#configuration)
- [Contributing](#contributing)
- [Acknowledgments](#acknowledgments)

</details>

## About the Project

Fuel Route Planner is a REST API for road trips in the contiguous United States. It resolves city names offline, fetches road geometry from OSRM, and uses station prices to estimate where to refuel and how much to buy. Results are available as JSON with GeoJSON features and as an interactive map.

![Fuel Route Planner showing the Chicago to Denver route with three demo fuel stops](docs/images/chicago-denver-demo.png)

*Chicago to Denver with synthetic station data. Basemap © 2026 Esri and its licensors. [Map attribution](https://doc.esri.com/en/arcgis-online/latest/reference/static-maps.html).*

### Built With

- [![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
- [![Django REST Framework](https://img.shields.io/badge/Django%20REST%20Framework-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.django-rest-framework.org/)
- [![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
- [![Leaflet](https://img.shields.io/badge/Leaflet-199900?style=for-the-badge&logo=leaflet&logoColor=white)](https://leafletjs.com/)

[Back to top](#readme-top)

## Getting Started

The repository includes synthetic fuel-station data for the **Chicago, IL → Denver, CO** demo. Station names and prices in that dataset are illustrative.

### Prerequisites

- For Docker, install Docker with Compose and have Python available to generate the development secret.
- For local setup, use Python 3.12 or newer.

### Installation

```bash
git clone https://github.com/0alfajar/Fuel-Route-Planner-API.git
cd Fuel-Route-Planner-API
```

#### Run with Docker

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

#### Run locally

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

[Back to top](#readme-top)

## Usage

With the app running, open the [Chicago–Denver demo map](http://localhost:8000/api/v1/route/?start=Chicago%2C%20IL&finish=Denver%2C%20CO&format=html) or import the [Postman collection](docs/postman_collection.json).

### API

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

A successful JSON response includes the resolved endpoints, route distance and duration, estimated fuel cost and volume, an ordered list of fuel stops, and a GeoJSON feature collection.

| Status | Meaning |
| --- | --- |
| `400` | A required location is missing or invalid |
| `422` | The station data cannot support a feasible fuel plan for the route |
| `429` | The API request limit was reached |
| `502` | The routing service is unavailable or could not provide a route |

### Station Data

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

### Planning Assumptions

- The default vehicle has a 500-mile range and uses one gallon per 10 miles. It starts with enough fuel to reach its first stop within 50 miles.
- Stations are located at city centers. The planner considers stations within 10 miles of the route and estimates fuel use from route mileage.
- The stop-selection algorithm balances fuel cost against a configurable per-stop penalty. That approach produces a cost estimate and can miss the lowest-cost plan.
- OSRM supplies the driving route. The application caches route responses by coordinates.

### Configuration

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

[Back to top](#readme-top)

## Contributing

For bug reports, include the route inputs, the response status, and steps to reproduce the issue. Use synthetic station data in shared examples. [Open a GitHub issue](https://github.com/0alfajar/Fuel-Route-Planner-API/issues/new).

Run the local checks before opening a pull request.

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python manage.py check
```

The test suite mocks OSRM and uses its own database and cache.

[Back to top](#readme-top)

## Acknowledgments

- [OSRM](https://project-osrm.org/) for road routing based on OpenStreetMap data.
- [U.S. Census Gazetteer Files](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.2024.html) for place coordinates.
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template) for the README structure.

[Back to top](#readme-top)
