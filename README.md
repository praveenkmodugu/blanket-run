
# Blanket Run

**A little warmth goes a long way.**

Blanket Run is a winter donation coordination system that helps people share available blankets and jackets with their local community.

## The Problem

During winter, many people need warm clothing. Others may have unused blankets and jackets in good condition but lack a simple way to share them.

Blanket Run provides a platform to register and discover available winter donations.

## Features

- Register blanket and jacket donations.
- Specify quantity, location, and condition.
- Add optional notes.
- Browse community donations.
- View donation statistics.
- Refresh the donation list.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python 3.13, AWS Lambda |
| API | AWS SAM, API Gateway |
| Database | DynamoDB-compatible database |
| Local development | ExtendDB, Docker, GitHub Codespaces |

## How It Works

1. A donor submits a donation through the website.
2. The frontend sends a request to the backend API.
3. The Python Lambda function validates the information.
4. The donation is stored in the database.
5. The website retrieves and displays community donations.

## Local Development in GitHub Codespaces

The local development server (`dev_server.py`) serves the frontend and proxies `/api/donations` requests to the local AWS SAM backend.

Start the backend in one terminal:

```bash
sam local start-api \
  --docker-network blanket-run-network \
  --env-vars env.local.json \
  --region ap-south-1
```

Start the frontend and API proxy in a second terminal:

```bash
python3 dev_server.py
```

Open the forwarded port `8080` in GitHub Codespaces to access the application.

The ExtendDB database must also be running for donation operations to work.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/donations` | Retrieve donations |
| POST | `/donations` | Register a donation |
| OPTIONS | `/donations` | Handle CORS preflight requests |

## Project Structure

```text
blanket-run/
├── dev_server.py
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── src/
│   ├── app.py
│   └── requirements.txt
├── template.yaml
├── requirements.txt
├── .gitignore
└── README.md
```

## Current Status

- Frontend implemented.
- Donation registration working.
- Donation retrieval working.
- Local database integration tested.
- Browser-to-backend communication verified.
- AWS SAM template validation passed.
- SAM container build passed.
- GitHub repository updated.

**Note:** AWS cloud deployment has not yet been performed. The current verified implementation runs locally in GitHub Codespaces.

## Future Improvements

- Donor authentication.
- Donation collection and fulfilment workflow.
- Donation moderation.
- Improved API security.
- Automated testing.
- AWS deployment and monitoring.

## Repository

[GitHub - Blanket Run](https://github.com/praveenkmodugu/blanket-run)

---

Made to share warmth.
