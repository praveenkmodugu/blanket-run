
# Blanket Run

**A little warmth goes a long way.**

Blanket Run is a winter donation coordination platform that helps communities organize blanket and jacket donations, manage collection-point inventory, and make available supplies easier to discover.

## The Problem

During winter, shelters and vulnerable communities need warm clothing. Meanwhile, people may have unused blankets and jackets but lack an effective way to coordinate their distribution.

Blanket Run aims to connect community contributions with organized collection and inventory management.

## Features

### Donations
- Register blanket and jacket donations.
- Specify quantity, location, condition and optional notes.
- Browse community donations.
- View donation statistics.

### Collection Points
- Register collection points with names and locations.
- Browse registered collection points.
- View available blankets and jackets at each location.

### Inventory Management
- Receive blankets and jackets at collection points.
- Validate item types and quantities.
- Record inventory receipts.
- Update stock using conditional database transactions.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python 3.13, AWS Lambda |
| API | AWS SAM, API Gateway |
| Database | DynamoDB-compatible ExtendDB |
| Local development | Docker, GitHub Codespaces |

## How It Works

1. A donor registers available blankets or jackets.
2. Collection points are registered with their locations.
3. Received items are added to collection-point inventory.
4. The backend validates requests and stores records.
5. The website retrieves and displays donations and available inventory.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/donations` | Retrieve donations |
| POST | `/donations` | Register a donation |
| GET | `/collection-points` | List collection points |
| POST | `/collection-points` | Register a collection point |
| POST | `/collection-points/inventory` | Receive inventory |

## Local Development

The project runs locally in GitHub Codespaces using AWS SAM, Docker and ExtendDB.

### 1. Activate the Python environment

```bash
source .venv/bin/activate
```

### 2. Build the Lambda application

```bash
sam build --use-container --template-file template.yaml
```

### 3. Start the backend

Ensure the ExtendDB container is running on `blanket-run-network`.

```bash
sam local start-api \
  --template .aws-sam/build/template.yaml \
  --docker-network blanket-run-network \
  --env-vars env.local.json \
  --region ap-south-1
```

### 4. Start the frontend and API proxy

In a second terminal:

```bash
python3 dev_server.py
```

Open the forwarded port `8080` in GitHub Codespaces.

### 5. Run automated tests

```bash
python3 -m unittest discover -s tests -v
```

## Current Status

- Donation registration and retrieval implemented.
- Donation statistics displayed in the frontend.
- Collection-point registration and retrieval implemented.
- Inventory receiving implemented.
- Frontend connected to collection-point and inventory APIs.
- Conditional inventory updates and transactional receipts implemented.
- Local database integration verified.
- Browser-to-backend communication verified.
- Automated backend tests passing.
- SAM container build successful.

**Deployment note:** The currently verified implementation runs locally in GitHub Codespaces. AWS cloud deployment has not yet been performed.

## Future Improvements

- Shelter needs and requests.
- Volunteer pickup coordination.
- Inventory reservation and fulfilment.
- Delivery tracking.
- Authentication and authorization.
- Moderation and improved API security.
- AWS deployment and monitoring.

## Repository

[GitHub - Blanket Run](https://github.com/praveenkmodugu/blanket-run)

---

Made to share warmth.
