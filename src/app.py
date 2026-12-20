import base64
import binascii
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3

import botocore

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

# Use a low-level client for transactions with DynamoDB AttributeValue data.
dynamodb_client = boto3.client("dynamodb", **db_options)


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
        "record_type": "donation",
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


def claim_pickup(event):
    body = event.get("body") or ""

    try:
        data = json.loads(body) if isinstance(body, str) else body
    except (json.JSONDecodeError, UnicodeDecodeError):
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    donation_id = data.get("donation_id")
    volunteer_name = data.get("volunteer_name")

    if not isinstance(donation_id, str) or not donation_id.strip():
        return make_response(400, {
            "error": "donation_id is required"
        })

    if not isinstance(volunteer_name, str) or not volunteer_name.strip():
        return make_response(400, {
            "error": "volunteer_name is required"
        })

    donation_id = donation_id.strip()
    volunteer_name = volunteer_name.strip()

    if len(volunteer_name) > 100:
        return make_response(400, {
            "error": "volunteer_name is too long"
        })

    result = table.get_item(
        Key={"id": donation_id},
        ConsistentRead=True,
    )

    donation = result.get("Item")

    if not donation or donation.get("record_type", "donation") != "donation":
        return make_response(404, {
            "error": "Donation not found"
        })

    if donation.get("status", "available") != "available":
        return make_response(409, {
            "error": "This donation is no longer available"
        })

    claimed_at = datetime.now(timezone.utc).isoformat()

    try:
        update_result = table.update_item(
            Key={"id": donation_id},
            UpdateExpression=(
                "SET #record_type = :donation, "
                "#status = :claimed, "
                "#claimed_by = :volunteer_name, "
                "#claimed_at = :claimed_at"
            ),
            ConditionExpression=(
                "(attribute_not_exists(#record_type) "
                "OR #record_type = :donation) "
                "AND "
                "(attribute_not_exists(#status) "
                "OR #status = :available)"
            ),
            ExpressionAttributeNames={
                "#record_type": "record_type",
                "#status": "status",
                "#claimed_by": "claimed_by",
                "#claimed_at": "claimed_at",
            },
            ExpressionAttributeValues={
                ":donation": "donation",
                ":available": "available",
                ":claimed": "claimed",
                ":volunteer_name": volunteer_name,
                ":claimed_at": claimed_at,
            },
            ReturnValues="ALL_NEW",
        )

    except botocore.exceptions.ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return make_response(409, {
                "error": "Another volunteer has already claimed this donation"
            })
        raise

    return make_response(200, {
        "message": "Pickup claimed successfully",
        "donation": update_result["Attributes"],
    })


def complete_pickup(event):
    body = event.get("body") or ""

    try:
        data = json.loads(body) if isinstance(body, str) else body
    except (json.JSONDecodeError, UnicodeDecodeError):
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    donation_id = data.get("donation_id")
    volunteer_name = data.get("volunteer_name")

    if not isinstance(donation_id, str) or not donation_id.strip():
        return make_response(400, {
            "error": "donation_id is required"
        })

    if not isinstance(volunteer_name, str) or not volunteer_name.strip():
        return make_response(400, {
            "error": "volunteer_name is required"
        })

    donation_id = donation_id.strip()
    volunteer_name = volunteer_name.strip()

    result = table.get_item(
        Key={"id": donation_id},
        ConsistentRead=True,
    )

    donation = result.get("Item")

    if not donation or donation.get("record_type", "donation") != "donation":
        return make_response(404, {
            "error": "Donation not found"
        })

    if donation.get("status") != "claimed":
        return make_response(409, {
            "error": "This donation has not been claimed"
        })

    if donation.get("claimed_by") != volunteer_name:
        return make_response(403, {
            "error": "Only the claiming volunteer can complete this pickup"
        })

    collected_at = datetime.now(timezone.utc).isoformat()

    try:
        update_result = table.update_item(
            Key={"id": donation_id},
            UpdateExpression=(
                "SET #status = :collected, "
                "#collected_at = :collected_at"
            ),
            ConditionExpression=(
                "#record_type = :donation "
                "AND #status = :claimed "
                "AND #claimed_by = :volunteer_name"
            ),
            ExpressionAttributeNames={
                "#record_type": "record_type",
                "#status": "status",
                "#claimed_by": "claimed_by",
                "#collected_at": "collected_at",
            },
            ExpressionAttributeValues={
                ":donation": "donation",
                ":claimed": "claimed",
                ":collected": "collected",
                ":volunteer_name": volunteer_name,
                ":collected_at": collected_at,
            },
            ReturnValues="ALL_NEW",
        )

    except botocore.exceptions.ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return make_response(409, {
                "error": "Pickup status changed. Please refresh and try again."
            })
        raise

    return make_response(200, {
        "message": "Pickup marked as collected successfully",
        "donation": update_result["Attributes"],
    })



def create_collection_point(event):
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
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return make_response(400, {"error": "name is required"})

    name = name.strip()

    if len(name) > 100:
        return make_response(400, {"error": "name is too long"})

    location = data.get("location")

    if not isinstance(location, str) or not location.strip():
        return make_response(400, {"error": "location is required"})

    location = location.strip()

    if len(location) > 100:
        return make_response(400, {"error": "location is too long"})

    collection_point = {
        "id": str(uuid.uuid4()),
        "record_type": "collection_point",
        "name": name,
        "location": location,
        "blankets_available": 0,
        "jackets_available": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
}

    table.put_item(Item=collection_point)

    return make_response(201, {
        "message": "Collection point registered successfully",
        "collection_point": collection_point,
    })

def receive_inventory(event):
    body = event.get("body") or ""

    try:
        data = json.loads(body) if isinstance(body, str) else body
    except (json.JSONDecodeError, UnicodeDecodeError):
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    collection_point_id = data.get("collection_point_id")

    if not isinstance(collection_point_id, str) or not collection_point_id.strip():
        return make_response(400, {
            "error": "collection_point_id is required"
        })

    collection_point_id = collection_point_id.strip()

    item_type = str(data.get("item_type", "")).strip().lower()

    if item_type not in ("blanket", "jacket"):
        return make_response(400, {
            "error": "item_type must be blanket or jacket"
        })

    quantity = data.get("quantity")

    if isinstance(quantity, bool) or not isinstance(quantity, (int, str)):
        return make_response(400, {
            "error": "quantity must be a whole number"
        })

    if isinstance(quantity, str) and not quantity.strip().isdigit():
        return make_response(400, {
            "error": "quantity must be a whole number"
        })

    quantity = int(quantity)

    if quantity < 1 or quantity > 500:
        return make_response(400, {
            "error": "quantity must be between 1 and 500"
        })

    inventory_field = (
        "blankets_available"
        if item_type == "blanket"
        else "jackets_available"
    )

    # Read the latest inventory before updating it.
    point_result = table.get_item(
        Key={"id": collection_point_id},
        ConsistentRead=True,
    )

    collection_point = point_result.get("Item")

    if (
        not collection_point
        or collection_point.get("record_type") != "collection_point"
    ):
        return make_response(404, {
            "error": "Collection point not found"
        })

    current_value = collection_point.get(inventory_field, 0)

    try:
        current_quantity = int(current_value)

        if (
            Decimal(str(current_value)) != Decimal(current_quantity)
            or current_quantity < 0
        ):
            raise ValueError("Invalid inventory quantity")

    except (ValueError, TypeError, ArithmeticError):
        return make_response(500, {
            "error": "Stored inventory quantity is invalid"
        })

    new_quantity = current_quantity + quantity

    if inventory_field in collection_point:
        inventory_condition = (
            "#inventory = :old_quantity AND #type = :type"
        )
        inventory_values = {
            ":new_quantity": {"N": str(new_quantity)},
            ":old_quantity": {"N": str(current_quantity)},
            ":type": {"S": "collection_point"},
        }
    else:
        inventory_condition = (
            "attribute_not_exists(#inventory) AND #type = :type"
        )
        inventory_values = {
            ":new_quantity": {"N": str(new_quantity)},
            ":type": {"S": "collection_point"},
        }

    receipt = {
        "id": str(uuid.uuid4()),
        "record_type": "inventory_receipt",
        "collection_point_id": collection_point_id,
        "item_type": item_type,
        "quantity": quantity,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(
        "SDK versions: boto3=%s botocore=%s",
        boto3.__version__,
        botocore.__version__,
    )

    logger.info(
        "Inventory transaction debug: table=%s endpoint=%s key=%s schema=%s",
        TABLE_NAME,
        table.meta.client.meta.endpoint_url,
        {"id": collection_point_id},
        table.meta.client.describe_table(
            TableName=TABLE_NAME
        )["Table"]["KeySchema"],
    )

    logger.info(
        "Inventory update inputs: %s",
        json.dumps({
            "table": TABLE_NAME,
            "collection_point_id": collection_point_id,
            "inventory_field": inventory_field,
            "current_quantity": current_quantity,
            "new_quantity": new_quantity,
            "condition": inventory_condition,
            "values": inventory_values,
            "receipt_id": receipt["id"],
        }, default=str),
    )

    dynamodb_client.transact_write_items(
        TransactItems=[
                        {
                "Update": {
                    "TableName": TABLE_NAME,
                    "Key": {
                        "id": {"S": collection_point_id}
                    },
                    "UpdateExpression": "SET #inventory = :new_quantity",
                    "ConditionExpression": inventory_condition,
                    "ExpressionAttributeNames": {
                        "#inventory": inventory_field,
                        "#type": "record_type",
                    },
                    "ExpressionAttributeValues": inventory_values,
                }
            },
            {
                "Put": {
                    "TableName": TABLE_NAME,
                    "Item": {
                        "id": {"S": receipt["id"]},
                        "record_type": {"S": "inventory_receipt"},
                        "collection_point_id": {"S": collection_point_id},
                        "item_type": {"S": item_type},
                        "quantity": {"N": str(quantity)},
                        "created_at": {"S": receipt["created_at"]},
                    },
                    "ConditionExpression": "attribute_not_exists(id)",
                }
            },
        ]
    )

    return make_response(201, {
        "message": "Inventory received successfully",
        "inventory_receipt": receipt,
    })



def list_donations():
    scan_options = {"Limit": 100}
    donations = []

    while True:
        result = table.scan(**scan_options)

        for item in result.get("Items", []):
            # Support older donations without a record_type field.
            if item.get("record_type", "donation") == "donation":
                donations.append(item)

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


def _parse_nonnegative_quantity(value, field_name):
    """Validate a non-negative whole-number shelter quantity."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{field_name} must be a whole number")

    if isinstance(value, str) and not value.strip().isdigit():
        raise ValueError(f"{field_name} must be a whole number")

    quantity = int(value)

    if quantity < 0 or quantity > 5000:
        raise ValueError(f"{field_name} must be between 0 and 5000")

    return quantity


def create_shelter(event):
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
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return make_response(400, {"error": "name is required"})

    name = name.strip()

    if len(name) > 100:
        return make_response(400, {"error": "name is too long"})

    location = data.get("location")

    if not isinstance(location, str) or not location.strip():
        return make_response(400, {"error": "location is required"})

    location = location.strip()

    if len(location) > 100:
        return make_response(400, {"error": "location is too long"})

    try:
        blankets_requested = _parse_nonnegative_quantity(
            data.get("blankets_requested", 0),
            "blankets_requested",
        )
        jackets_requested = _parse_nonnegative_quantity(
            data.get("jackets_requested", 0),
            "jackets_requested",
        )
    except ValueError as error:
        return make_response(400, {"error": str(error)})

    now = datetime.now(timezone.utc).isoformat()

    shelter = {
        "id": str(uuid.uuid4()),
        "record_type": "shelter",
        "name": name,
        "location": location,
        "blankets_requested": blankets_requested,
        "blankets_reserved": 0,
        "blankets_fulfilled": 0,
        "jackets_requested": jackets_requested,
        "jackets_reserved": 0,
        "jackets_fulfilled": 0,
        "created_at": now,
        "updated_at": now,
    }

    table.put_item(Item=shelter)

    shelter["blankets_remaining"] = blankets_requested
    shelter["jackets_remaining"] = jackets_requested

    return make_response(201, {
        "message": "Shelter registered successfully",
        "shelter": shelter,
    })


def list_shelters():
    scan_options = {"Limit": 100}
    shelters = []

    while True:
        result = table.scan(**scan_options)

        for item in result.get("Items", []):
            if item.get("record_type") != "shelter":
                continue

            blankets_requested = int(item.get("blankets_requested", 0))
            blankets_reserved = int(item.get("blankets_reserved", 0))
            blankets_fulfilled = int(item.get("blankets_fulfilled", 0))

            jackets_requested = int(item.get("jackets_requested", 0))
            jackets_reserved = int(item.get("jackets_reserved", 0))
            jackets_fulfilled = int(item.get("jackets_fulfilled", 0))

            item["blankets_remaining"] = max(
                0,
                blankets_requested - blankets_reserved - blankets_fulfilled,
            )

            item["jackets_remaining"] = max(
                0,
                jackets_requested - jackets_reserved - jackets_fulfilled,
            )

            shelters.append(item)

        last_evaluated_key = result.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        scan_options["ExclusiveStartKey"] = last_evaluated_key

    shelters.sort(
        key=lambda item: item.get("created_at", ""),
        reverse=True,
    )

    return make_response(200, {
        "count": len(shelters),
        "shelters": shelters,
    })



def update_shelter_needs(event):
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
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    shelter_id = data.get("shelter_id")

    if not isinstance(shelter_id, str) or not shelter_id.strip():
        return make_response(400, {
            "error": "shelter_id is required"
        })

    shelter_id = shelter_id.strip()

    requested_fields = (
        "blankets_requested",
        "jackets_requested",
    )

    supplied_fields = [
        field for field in requested_fields if field in data
    ]

    if not supplied_fields:
        return make_response(400, {
            "error": "At least one requested quantity must be provided"
        })

    try:
        new_quantities = {
            field: _parse_nonnegative_quantity(data[field], field)
            for field in supplied_fields
        }
    except ValueError as error:
        return make_response(400, {"error": str(error)})

    shelter_result = table.get_item(
        Key={"id": shelter_id},
        ConsistentRead=True,
    )

    shelter = shelter_result.get("Item")

    if not shelter or shelter.get("record_type") != "shelter":
        return make_response(404, {
            "error": "Shelter not found"
        })

    expression_names = {
        "#record_type": "record_type",
        "#updated_at": "updated_at",
    }

    expression_values = {
        ":record_type": "shelter",
        ":updated_at": datetime.now(timezone.utc).isoformat(),
    }

    update_parts = [
        "#updated_at = :updated_at"
    ]

    condition_parts = [
        "#record_type = :record_type"
    ]

    for requested_field, new_quantity in new_quantities.items():
        prefix = requested_field.replace("_requested", "")

        reserved_field = f"{prefix}_reserved"
        fulfilled_field = f"{prefix}_fulfilled"

        try:
            stored_values = {
                requested_field: Decimal(str(shelter.get(requested_field, 0))),
                reserved_field: Decimal(str(shelter.get(reserved_field, 0))),
                fulfilled_field: Decimal(str(shelter.get(fulfilled_field, 0))),
            }

            for field, value in stored_values.items():
                if (
                    not value.is_finite()
                    or value != value.to_integral_value()
                    or value < 0
                ):
                    raise ValueError(f"Invalid stored value: {field}")

        except (ArithmeticError, TypeError, ValueError):
            return make_response(500, {
                "error": "Stored shelter quantities are invalid"
            })

        allocated_quantity = (
            stored_values[reserved_field]
            + stored_values[fulfilled_field]
        )

        if Decimal(new_quantity) < allocated_quantity:
            return make_response(409, {
                "error": (
                    f"{requested_field} cannot be lower than "
                    "the reserved and fulfilled quantities"
                )
            })

        requested_name = f"#{requested_field}"
        reserved_name = f"#{reserved_field}"
        fulfilled_name = f"#{fulfilled_field}"

        new_value_name = f":new_{requested_field}"
        old_requested_name = f":old_{requested_field}"
        old_reserved_name = f":old_{reserved_field}"
        old_fulfilled_name = f":old_{fulfilled_field}"

        expression_names[requested_name] = requested_field
        expression_names[reserved_name] = reserved_field
        expression_names[fulfilled_name] = fulfilled_field

        expression_values[new_value_name] = new_quantity
        expression_values[old_requested_name] = stored_values[requested_field]
        expression_values[old_reserved_name] = stored_values[reserved_field]
        expression_values[old_fulfilled_name] = stored_values[fulfilled_field]

        update_parts.append(
            f"{requested_name} = {new_value_name}"
        )

        condition_parts.extend([
            f"{requested_name} = {old_requested_name}",
            f"{reserved_name} = {old_reserved_name}",
            f"{fulfilled_name} = {old_fulfilled_name}",
        ])

    try:
        update_result = table.update_item(
            Key={"id": shelter_id},
            UpdateExpression="SET " + ", ".join(update_parts),
            ConditionExpression=" AND ".join(condition_parts),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW",
        )

    except botocore.exceptions.ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")

        if error_code == "ConditionalCheckFailedException":
            return make_response(409, {
                "error": (
                    "Shelter requirements or allocations changed. "
                    "Refresh the shelter and try again."
                )
            })

        raise

    updated_shelter = update_result.get("Attributes", {})

    for prefix in ("blankets", "jackets"):
        requested = int(updated_shelter.get(f"{prefix}_requested", 0))
        reserved = int(updated_shelter.get(f"{prefix}_reserved", 0))
        fulfilled = int(updated_shelter.get(f"{prefix}_fulfilled", 0))

        updated_shelter[f"{prefix}_remaining"] = (
            requested - reserved - fulfilled
        )

    return make_response(200, {
        "message": "Shelter needs updated successfully",
        "shelter": updated_shelter,
    })


def list_shelter_matches():
    """Match shelter requirements with stock in the same locality."""
    scan_options = {"Limit": 100}
    shelters = []
    collection_points = []

    # Retrieve both record types, following database pagination.
    while True:
        result = table.scan(**scan_options)

        for item in result.get("Items", []):
            if item.get("record_type") == "shelter":
                shelters.append(item)

            elif item.get("record_type") == "collection_point":
                collection_points.append(item)

        last_evaluated_key = result.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        scan_options["ExclusiveStartKey"] = last_evaluated_key

    def normalize_locality(location):
        if not isinstance(location, str):
            return ""

        locality = location.split(",", 1)[0]
        return " ".join(locality.casefold().split())

    # Group collection points by their locality.
    inventory_by_locality = {}

    for point in collection_points:
        locality = normalize_locality(point.get("location"))

        if not locality:
            continue

        inventory_by_locality.setdefault(locality, []).append(point)

    matches = []

    for shelter in shelters:
        locality = normalize_locality(shelter.get("location"))

        matching_points = inventory_by_locality.get(locality, [])

        blankets_requested = int(
            shelter.get("blankets_requested", 0)
        )
        blankets_reserved = int(
            shelter.get("blankets_reserved", 0)
        )
        blankets_fulfilled = int(
            shelter.get("blankets_fulfilled", 0)
        )

        jackets_requested = int(
            shelter.get("jackets_requested", 0)
        )
        jackets_reserved = int(
            shelter.get("jackets_reserved", 0)
        )
        jackets_fulfilled = int(
            shelter.get("jackets_fulfilled", 0)
        )

        blankets_remaining = (
            blankets_requested - blankets_reserved - blankets_fulfilled
        )

        jackets_remaining = (
            jackets_requested - jackets_reserved - jackets_fulfilled
        )

        blankets_on_hand = sum(
            int(point.get("blankets_available", 0))
            for point in matching_points
        )

        jackets_on_hand = sum(
            int(point.get("jackets_available", 0))
            for point in matching_points
        )

        matches.append({
            "shelter_id": shelter["id"],
            "shelter_name": shelter.get("name", ""),
            "location": shelter.get("location", ""),
            "matching_collection_points": [
                {
                    "id": point["id"],
                    "name": point.get("name", ""),
                    "location": point.get("location", ""),
                    "blankets_available": int(
                        point.get("blankets_available", 0)
                    ),
                    "jackets_available": int(
                        point.get("jackets_available", 0)
                    ),
                }
                for point in matching_points
            ],
            "blankets": {
                "remaining_need": blankets_remaining,
                "stock_on_hand": blankets_on_hand,
                "potential_coverage": min(
                    blankets_remaining,
                    blankets_on_hand,
                ),
                "shortfall": max(
                    0,
                    blankets_remaining - blankets_on_hand,
                ),
            },
            "jackets": {
                "remaining_need": jackets_remaining,
                "stock_on_hand": jackets_on_hand,
                "potential_coverage": min(
                    jackets_remaining,
                    jackets_on_hand,
                ),
                "shortfall": max(
                    0,
                    jackets_remaining - jackets_on_hand,
                ),
            },
        })

    matches.sort(key=lambda item: item["shelter_name"].casefold())

    return make_response(200, {
        "count": len(matches),
        "matching_basis": "normalized locality name",
        "matches": matches,
    })


def reserve_shelter_inventory(event):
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
        return make_response(400, {
            "error": "Request body must contain valid JSON"
        })

    if not isinstance(data, dict):
        return make_response(400, {
            "error": "Request body must be a JSON object"
        })

    shelter_id = data.get("shelter_id")
    collection_point_id = data.get("collection_point_id")
    volunteer_name = data.get("volunteer_name")
    item_type = str(data.get("item_type", "")).strip().lower()

    for field, value in (
        ("shelter_id", shelter_id),
        ("collection_point_id", collection_point_id),
        ("volunteer_name", volunteer_name),
    ):
        if not isinstance(value, str) or not value.strip():
            return make_response(400, {
                "error": f"{field} is required"
            })

    shelter_id = shelter_id.strip()
    collection_point_id = collection_point_id.strip()
    volunteer_name = volunteer_name.strip()

    if len(volunteer_name) > 100:
        return make_response(400, {
            "error": "volunteer_name is too long"
        })

    if item_type not in ("blanket", "jacket"):
        return make_response(400, {
            "error": "item_type must be blanket or jacket"
        })

    try:
        quantity = _parse_nonnegative_quantity(
            data.get("quantity"),
            "quantity",
        )
    except ValueError as error:
        return make_response(400, {"error": str(error)})

    if quantity < 1 or quantity > 500:
        return make_response(400, {
            "error": "quantity must be between 1 and 500"
        })

    # Retrieve the latest shelter and collection-point records.
    point_result = table.get_item(
        Key={"id": collection_point_id},
        ConsistentRead=True,
    )

    shelter_result = table.get_item(
        Key={"id": shelter_id},
        ConsistentRead=True,
    )

    collection_point = point_result.get("Item")
    shelter = shelter_result.get("Item")

    if (
        not collection_point
        or collection_point.get("record_type") != "collection_point"
    ):
        return make_response(404, {
            "error": "Collection point not found"
        })

    if not shelter or shelter.get("record_type") != "shelter":
        return make_response(404, {
            "error": "Shelter not found"
        })

    # Verify that both records belong to the same locality.
    def normalize_locality(location):
        if not isinstance(location, str):
            return ""

        return " ".join(
            location.split(",", 1)[0].casefold().split()
        )

    shelter_locality = normalize_locality(shelter.get("location"))
    point_locality = normalize_locality(
        collection_point.get("location")
    )

    if not shelter_locality or shelter_locality != point_locality:
        return make_response(400, {
            "error": "Shelter and collection point must be in the same locality"
        })

    inventory_field = (
        "blankets_available"
        if item_type == "blanket"
        else "jackets_available"
    )

    requested_field = f"{item_type}s_requested"
    reserved_field = f"{item_type}s_reserved"
    fulfilled_field = f"{item_type}s_fulfilled"

    try:
        def stored_quantity(record, field):
            value = Decimal(str(record.get(field, 0)))

            if (
                not value.is_finite()
                or value != value.to_integral_value()
                or value < 0
            ):
                raise ValueError(f"Invalid stored quantity: {field}")

            return int(value)

        current_stock = stored_quantity(
            collection_point,
            inventory_field,
        )

        requested = stored_quantity(shelter, requested_field)
        reserved = stored_quantity(shelter, reserved_field)
        fulfilled = stored_quantity(shelter, fulfilled_field)

    except (ArithmeticError, TypeError, ValueError):
        return make_response(500, {
            "error": "Stored inventory or shelter quantities are invalid"
        })

    if current_stock < quantity:
        return make_response(409, {
            "error": "Insufficient collection-point inventory"
        })

    remaining_need = requested - reserved - fulfilled

    if remaining_need < 0:
        return make_response(500, {
            "error": "Stored shelter allocations are inconsistent"
        })

    if remaining_need < quantity:
        return make_response(409, {
            "error": "Reservation exceeds the shelter's remaining need"
        })

    now = datetime.now(timezone.utc).isoformat()

    reservation = {
        "id": str(uuid.uuid4()),
        "record_type": "reservation",
        "shelter_id": shelter_id,
        "collection_point_id": collection_point_id,
        "item_type": item_type,
        "quantity": quantity,
        "volunteer_name": volunteer_name,
        "status": "reserved",
        "created_at": now,
        "updated_at": now,
    }

    # Atomically update inventory, shelter allocation and reservation.
    try:
        dynamodb_client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": TABLE_NAME,
                        "Key": {
                            "id": {"S": collection_point_id}
                        },
                        "UpdateExpression": (
                            "SET #inventory = #inventory - :quantity"
                        ),
                        "ConditionExpression": (
                            "#record_type = :collection_point "
                            "AND #inventory >= :quantity"
                        ),
                        "ExpressionAttributeNames": {
                            "#record_type": "record_type",
                            "#inventory": inventory_field,
                        },
                        "ExpressionAttributeValues": {
                            ":collection_point": {
                                "S": "collection_point"
                            },
                            ":quantity": {"N": str(quantity)},
                        },
                    }
                },
                {
                    "Update": {
                        "TableName": TABLE_NAME,
                        "Key": {
                            "id": {"S": shelter_id}
                        },
                        "UpdateExpression": (
                            "SET #reserved = #reserved + :quantity, "
                            "#updated_at = :updated_at"
                        ),
                        "ConditionExpression": (
                            "#record_type = :shelter "
                            "AND #requested = :old_requested "
                            "AND #reserved = :old_reserved "
                            "AND #fulfilled = :old_fulfilled"
                        ),
                        "ExpressionAttributeNames": {
                            "#record_type": "record_type",
                            "#requested": requested_field,
                            "#reserved": reserved_field,
                            "#fulfilled": fulfilled_field,
                            "#updated_at": "updated_at",
                        },
                        "ExpressionAttributeValues": {
                            ":shelter": {"S": "shelter"},
                            ":quantity": {"N": str(quantity)},
                            ":updated_at": {"S": now},
                            ":old_requested": {
                                "N": str(requested)
                            },
                            ":old_reserved": {
                                "N": str(reserved)
                            },
                            ":old_fulfilled": {
                                "N": str(fulfilled)
                            },
                        },
                    }
                },
                {
                    "Put": {
                        "TableName": TABLE_NAME,
                        "Item": {
                            "id": {"S": reservation["id"]},
                            "record_type": {"S": "reservation"},
                            "shelter_id": {"S": shelter_id},
                            "collection_point_id": {
                                "S": collection_point_id
                            },
                            "item_type": {"S": item_type},
                            "quantity": {"N": str(quantity)},
                            "volunteer_name": {"S": volunteer_name},
                            "status": {"S": "reserved"},
                            "created_at": {"S": now},
                            "updated_at": {"S": now},
                        },
                        "ConditionExpression": "attribute_not_exists(id)",
                    }
                },
            ]
        )

    except botocore.exceptions.ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")

        if error_code in (
            "TransactionCanceledException",
            "TransactionConflictException",
            "ConditionalCheckFailedException",
        ):
            return make_response(409, {
                "error": (
                    "Stock or shelter requirements changed during reservation. "
                    "Refresh the records and try again."
                )
            })

        raise

    return make_response(201, {
        "message": "Inventory reserved successfully",
        "reservation": reservation,
        "collection_point_stock_remaining": current_stock - quantity,
        "shelter_remaining_need": remaining_need - quantity,
    })









def handler(event, context):
    method = event.get("httpMethod")

    if not method:
        method = event.get("requestContext", {}).get("http", {}).get("method")

    method = (method or "").upper()

    path = (
        event.get("path")
        or event.get("rawPath")
        or event.get("requestContext", {}).get("path")
        or event.get("requestContext", {}).get("http", {}).get("path")
        or "/donations"
    )

    # Handle API Gateway stage-prefixed paths.
    if path.startswith("/Prod/"):
        path = path[len("/Prod"):]

    path = path.rstrip("/") or "/"

    try:
        if method == "OPTIONS":
            return make_response(200, {"message": "OK"})

        if path == "/donations/claim":
            if method == "POST":
                return claim_pickup(event)

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/donations/collect":
            if method == "POST":
                return complete_pickup(event)

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/shelters/needs":
            if method == "POST":
                return update_shelter_needs(event)

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/shelters/reservations":
            if method == "POST":
                return reserve_shelter_inventory(event)

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/shelters/matches":
            if method == "GET":
                return list_shelter_matches()

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/shelters":
            if method == "POST":
                return create_shelter(event)

            if method == "GET":
                return list_shelters()

            return make_response(405, {
                "error": "Method not allowed"
            })




        if path == "/donations":
            if method == "POST":
                return create_donation(event)

            if method == "GET":
                return list_donations()

            return make_response(405, {"error": "Method not allowed"})

        if path == "/collection-points/inventory":
            if method == "POST":
                return receive_inventory(event)

            return make_response(405, {
                "error": "Method not allowed"
            })

        if path == "/collection-points":
            if method == "POST":
                return create_collection_point(event)

            if method == "GET":
                return list_collection_points()

            return make_response(405, {"error": "Method not allowed"})

        return make_response(404, {"error": "Endpoint not found"})

    except Exception as error:
        logger.exception("API request failed")

        error_response = getattr(error, "response", {})
        if error_response:
            logger.error(
                "Database error details: %s",
                json.dumps({
                    "error": error_response.get("Error"),
                    "cancellation_reasons": error_response.get(
                        "CancellationReasons"
                    ),
                }, default=str)
            )

        return make_response(500, {"error": "Internal server error"})


def list_collection_points():
    scan_options = {"Limit": 100}
    collection_points = []

    while True:
        result = table.scan(**scan_options)

        for item in result.get("Items", []):
            if item.get("record_type") == "collection_point":
                item.setdefault("blankets_available", 0)
                item.setdefault("jackets_available", 0)
                collection_points.append(item)

        last_evaluated_key = result.get("LastEvaluatedKey")

        if not last_evaluated_key:
            break

        scan_options["ExclusiveStartKey"] = last_evaluated_key

    collection_points.sort(
        key=lambda item: item.get("created_at", ""),
        reverse=True,
    )

    return make_response(200, {
        "count": len(collection_points),
        "collection_points": collection_points,
    })
