import base64
import binascii
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE_NAME = os.environ.get("TABLE_NAME", "BlanketRun")
ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL")

if ENDPOINT_URL:
    # Local ExtendDB configuration
    db_options = {
        "endpoint_url": ENDPOINT_URL,
        "region_name": "us-east-1",
        "aws_access_key_id": os.environ["LOCAL_DYNAMODB_ACCESS_KEY_ID"],
        "aws_secret_access_key": os.environ["LOCAL_DYNAMODB_SECRET_ACCESS_KEY"],
    }
else:
    # Real AWS Lambda configuration
    db_options = {
        "region_name": os.environ.get("AWS_REGION", "ap-south-1")
    }

dynamodb = boto3.resource("dynamodb", **db_options)
table = dynamodb.Table(TABLE_NAME)


def json_default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def make_response(status_code, data):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        },
        "body": json.dumps(data, default=json_default),
    }


def create_donation(event):
    body = event.get("body") or ""

    if event.get("isBase64Encoded") and body:
        try:
            body = base64.b64decode(body, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, TypeError, ValueError):
            return make_response(400, {
                "error": "Request body must contain valid Base64-encoded UTF-8"
            })

    try:
        data = json.loads(body) if isinstance(body, str) else body
    except (json.JSONDecodeError, UnicodeDecodeError):
        return make_response(400, {"error": "Request body must contain valid JSON"})

    if not isinstance(data, dict):
        return make_response(400, {"error": "Request body must be a JSON object"})

    item_type = str(data.get("item_type", "")).strip().lower()
    if item_type not in ("blanket", "jacket"):
        return make_response(400, {
            "error": "item_type must be blanket or jacket"
        })

    quantity = data.get("quantity")
    if isinstance(quantity, bool) or not isinstance(quantity, (int, str)):
        return make_response(400, {"error": "quantity must be a whole number"})

    if isinstance(quantity, str) and not quantity.strip().isdigit():
        return make_response(400, {"error": "quantity must be a whole number"})

    quantity = int(quantity)
    if quantity < 1 or quantity > 500:
        return make_response(400, {
            "error": "quantity must be between 1 and 500"
        })

    location = data.get("location")
    if not isinstance(location, str) or not location.strip():
        return make_response(400, {"error": "location is required"})

    location = location.strip()
    if len(location) > 100:
        return make_response(400, {"error": "location is too long"})

    condition = str(data.get("condition", "good")).strip().lower()
    if condition not in ("new", "good"):
        return make_response(400, {
            "error": "condition must be new or good"
        })

    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 500:
        return make_response(400, {"error": "notes must be 500 characters or fewer"})

    donation = {
        "id": str(uuid.uuid4()),
        "item_type": item_type,
        "quantity": quantity,
        "location": location,
        "condition": condition,
        "status": "available",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    if notes.strip():
        donation["notes"] = notes.strip()

    table.put_item(Item=donation)

    return make_response(201, {
        "message": "Donation registered successfully",
        "donation": donation,
    })



def list_donations():
    scan_options = {"Limit": 100}
    donations = []

    while True:
        result = table.scan(**scan_options)

        donations.extend(result.get("Items", []))

        last_evaluated_key = result.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        scan_options["ExclusiveStartKey"] = last_evaluated_key

    donations.sort(
        key=lambda item: item.get("created_at", ""),
        reverse=True,
    )

    return make_response(200, {
        "count": len(donations),
        "donations": donations,
    })



def handler(event, context):
    method = event.get("httpMethod")

    # Also support HTTP API-style events.
    if not method:
        method = event.get("requestContext", {}).get("http", {}).get("method")

    method = (method or "").upper()

    try:
        if method == "OPTIONS":
            return make_response(200, {"message": "OK"})

        if method == "POST":
            return create_donation(event)

        if method == "GET":
            return list_donations()

        return make_response(405, {"error": "Method not allowed"})

    except Exception:
        logger.exception("Donation API request failed")
        return make_response(500, {"error": "Internal server error"})
