# Blanket Run

**A little warmth goes a long way.**

Blanket Run is a winter donation coordination platform designed to connect community donations, collection-point inventory, shelter requirements, and volunteer pickup coordination.

The goal is simple: help communities turn donated blankets and jackets into organized, useful supplies for people who need warmth.

## The Problem

During winter, shelters and vulnerable communities need blankets and warm clothing. At the same time, people may have unused blankets and jackets but lack an effective way to coordinate their distribution.

Volunteer groups also face practical challenges:

- Knowing what supplies are available at each collection point.
- Understanding what nearby shelters need.
- Preventing multiple volunteers from claiming the same donation.
- Keeping inventory and shelter requirements consistent when allocations change.

Blanket Run aims to bring these workflows together in one platform.

## Features

### 1. Donation Management

- Register blanket and jacket donations.
- Record quantity, location, condition, and optional notes.
- Browse community donations.
- Track available, claimed, and collected donation statuses.
- Display donation statistics.

### 2. Collection-Point Management

- Register collection points with names and locations.
- Browse registered collection points.
- View available blankets and jackets at each location.
- Receive donated inventory at collection points.
- Record inventory receipts.

### 3. Inventory Management

- Track blanket and jacket quantities at collection points.
- Validate item types and quantities.
- Update stock through conditional database transactions.
- Prevent inventory updates from silently overwriting concurrent changes.

### 4. Volunteer Pickup Coordination

- Browse available community donations.
- Allow volunteers to claim available donations.
- Prevent competing volunteers from claiming the same donation through conditional database updates.
- Record the claiming volunteer and claim timestamp.
- Allow the claiming volunteer to mark a pickup as collected.
- Track active and completed pickups in the volunteer dashboard.

### 5. Shelter Management

- Register shelters with names and locations.
- Record requested blanket and jacket quantities.
- Retrieve registered shelters and their remaining requirements.
- Update changing shelter needs.
- Track reserved and fulfilled quantities separately.

### 6. Shelter-to-Inventory Matching

- Match shelters with collection points in the same locality.
- Aggregate available blanket and jacket stock across matching collection points.
- Calculate potential supply coverage.
- Identify shortages in shelter requirements.
- Handle paginated database results.

**Matching limitation:** The current prototype uses normalized locality-name matching. It does not calculate geographical distances or travel routes.

### 7. Atomic Shelter Inventory Reservations

A reservation API has been implemented using a DynamoDB transaction containing three operations:

1. Decrease available stock at a collection point.
2. Increase the shelter's reserved quantity.
3. Create a reservation record containing the shelter, collection point, volunteer, item type, quantity, and status.

The transaction uses conditional expressions to protect against insufficient stock and concurrent changes to shelter requirements.

**Verification limitation:** The reservation implementation passes automated tests using mocked DynamoDB clients, and its API validation has been tested locally. A successful reservation transaction against the live ExtendDB instance has not yet been verified.

Reservation cancellation, stock restoration, and completed shelter-delivery workflows are future improvements.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python 3.13, AWS Lambda |
| API development | AWS SAM CLI, API Gateway |
| Database integration | Boto3, DynamoDB-compatible ExtendDB |
| Containerization | Docker |
| Development environment | GitHub Codespaces |
| Version control | Git and GitHub |

## Architecture

The application uses a lightweight frontend and a Python Lambda backend.

```text
Donors and Volunteers
        |
        v
Frontend
HTML + CSS + JavaScript
        |
        v
Local Development API Proxy
        |
        v
AWS SAM Local API
        |
        v
Python AWS Lambda Function
        |
        v
Boto3
        |
        v
ExtendDB
(DynamoDB-compatible database)
```

The current prototype runs locally using AWS SAM CLI and ExtendDB. It has not yet been deployed to AWS cloud services.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/donations` | Retrieve donations |
| POST | `/donations` | Register a donation |
| POST | `/donations/claim` | Claim an available donation |
| POST | `/donations/collect` | Mark a claimed pickup as collected |
| GET | `/collection-points` | List collection points |
| POST | `/collection-points` | Register a collection point |
| POST | `/collection-points/inventory` | Receive inventory |
| GET | `/shelters` | List registered shelters |
| POST | `/shelters` | Register a shelter |
| POST | `/shelters/needs` | Update shelter requirements |
| GET | `/shelters/matches` | Match shelter requirements with local inventory |
| POST | `/shelters/reservations` | Reserve collection-point inventory for a shelter |

All API responses use JSON. The application also supports OPTIONS requests for CORS handling.

## Local Development

The project is developed and tested in GitHub Codespaces using Docker, AWS SAM CLI, and ExtendDB.

### Prerequisites

- Python 3.13
- Docker
- AWS SAM CLI
- Git
- A running ExtendDB instance
- The required local environment configuration

### 1. Activate the Python environment

```bash
source .venv/bin/activate
```

### 2. Build the application

```bash
sam build --use-container --template-file template.yaml
```

### 3. Start the local backend

Ensure ExtendDB is running on the configured Docker network and that `env.local.json` contains the required local database configuration.

```bash
sam local start-api \
  --template .aws-sam/build/template.yaml \
  --docker-network blanket-run-network \
  --env-vars env.local.json \
  --region ap-south-1
```

### 4. Start the frontend and API proxy

Open a second terminal:

```bash
python3 dev_server.py
```

Open the forwarded port `8080` in GitHub Codespaces.

### 5. Run automated tests

```bash
python3 -m unittest discover -s tests -v
```

### 6. Validate the SAM template

```bash
sam validate --lint
```

## Testing and Verification

The current codebase has **37 passing automated backend tests**.

The test suite covers:

- Donation registration and retrieval.
- Volunteer pickup claiming and completion.
- Duplicate-claim prevention.
- Collection-point registration and inventory receipts.
- Conditional inventory updates.
- Shelter registration and requirement updates.
- Protection against conflicting shelter changes.
- Locality-based shelter matching.
- Inventory aggregation and shortage calculations.
- Database pagination.
- Reservation validation and transaction construction.

Additional verification performed:

- Python syntax validation using `py_compile`.
- AWS SAM template validation using `sam validate --lint`.
- Successful container-based SAM build.
- Local API integration testing with ExtendDB.
- Browser-based volunteer pickup workflow testing.
- Live shelter registration, requirement updates, and inventory matching.

Reservation transaction tests currently use mocked database clients. Successful live reservation and concurrent reservation integration tests remain outstanding.

## Current Limitations and Future Improvements

- Complete and cancel shelter reservations.
- Restore inventory safely when reservations are cancelled.
- Complete shelter delivery fulfilment.
- Add a dedicated shelter-facing management interface.
- Replace locality-name matching with geographical distance calculations.
- Introduce volunteer authentication and verified accounts.
- Add stronger API authorization and security controls.
- Complete successful live reservation and concurrency testing.
- Deploy and monitor the application on AWS cloud services.

**Volunteer identity note:** The current prototype uses self-reported volunteer names. Verified user authentication has not been implemented.

**Deployment note:** The current implementation runs locally using AWS SAM CLI and ExtendDB. AWS cloud deployment has not been performed.

## Repository

[GitHub - Blanket Run](https://github.com/praveenkmodugu/blanket-run)

---

**Made to share warmth.**