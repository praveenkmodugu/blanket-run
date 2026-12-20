
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Make the backend module importable from the tests folder.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import app


class DonationAPITests(unittest.TestCase):

    def setUp(self):
        # Replace the real database table with a mock.
        self.table_patcher = patch.object(app, "table")
        self.mock_table = self.table_patcher.start()
        self.addCleanup(self.table_patcher.stop)

        # Replace the real low-level DynamoDB client with a mock.
        self.client_patcher = patch.object(app, "dynamodb_client")
        self.mock_dynamodb_client = self.client_patcher.start()
        self.addCleanup(self.client_patcher.stop)

    def make_event(self, method, body=None, path="/donations"):
        return {
            "httpMethod": method,
            "path": path,
            "body": json.dumps(body) if body is not None else None,
        }

    def test_valid_donation_is_registered(self):
        event = self.make_event("POST", {
            "item_type": "blanket",
            "quantity": 2,
            "location": "Guntur",
            "condition": "good",
            "notes": "Test donation",
        })

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(
            result["message"],
            "Donation registered successfully"
        )

        self.mock_table.put_item.assert_called_once()

        saved_item = self.mock_table.put_item.call_args.kwargs["Item"]

        self.assertEqual(saved_item["item_type"], "blanket")
        self.assertEqual(saved_item["quantity"], 2)
        self.assertEqual(saved_item["location"], "Guntur")

    def test_invalid_item_type_is_rejected(self):
        event = self.make_event("POST", {
            "item_type": "shoes",
            "quantity": 2,
            "location": "Guntur",
        })

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_invalid_quantity_is_rejected(self):
        event = self.make_event("POST", {
            "item_type": "blanket",
            "quantity": 0,
            "location": "Guntur",
        })

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_donations_can_be_retrieved(self):
        self.mock_table.scan.return_value = {
            "Items": [
                {
                    "id": "DONATION-1",
                    "item_type": "blanket",
                    "quantity": 2,
                    "created_at": "2026-12-18T10:00:00+00:00",
                },
                {
                    "id": "DONATION-2",
                    "item_type": "jacket",
                    "quantity": 1,
                    "created_at": "2026-12-19T10:00:00+00:00",
                },
            ]
        }

        response = app.handler(self.make_event("GET"), None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(result["count"], 2)
        self.assertEqual(
            result["donations"][0]["id"],
            "DONATION-2"
        )

    def test_options_request_returns_cors_headers(self):
        response = app.handler(self.make_event("OPTIONS"), None)

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(
            response["headers"]["Access-Control-Allow-Origin"],
            "*"
        )
        self.assertIn(
            "OPTIONS",
            response["headers"]["Access-Control-Allow-Methods"]
        )

    def test_malformed_json_is_rejected(self):
        event = {
            "httpMethod": "POST",
            "body": "{invalid json",
        }

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_missing_location_is_rejected(self):
        event = self.make_event("POST", {
            "item_type": "blanket",
            "quantity": 1,
        })

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_quantity_above_limit_is_rejected(self):
        event = self.make_event("POST", {
            "item_type": "blanket",
            "quantity": 501,
            "location": "Guntur",
        })

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_unsupported_method_is_rejected(self):
        event = self.make_event("DELETE")

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 405)
        self.mock_table.put_item.assert_not_called()

    def test_invalid_base64_body_is_rejected(self):
        event = {
            "httpMethod": "POST",
            "isBase64Encoded": True,
            "body": "a",
        }

        response = app.handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()


    def test_donation_retrieval_follows_pagination(self):
        self.mock_table.scan.side_effect = [
            {
                "Items": [
                    {
                        "id": "DONATION-1",
                        "item_type": "blanket",
                        "quantity": 2,
                        "created_at": "2026-12-18T10:00:00+00:00",
                    }
                ],
                "LastEvaluatedKey": {"id": "DONATION-1"},
            },
            {
                "Items": [
                    {
                        "id": "DONATION-2",
                        "item_type": "jacket",
                        "quantity": 1,
                        "created_at": "2026-12-19T10:00:00+00:00",
                    }
                ]
            },
        ]

        response = app.handler(self.make_event("GET"), None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(result["count"], 2)
        self.assertEqual(self.mock_table.scan.call_count, 2)
        self.assertEqual(
            self.mock_table.scan.call_args_list[1].kwargs["ExclusiveStartKey"],
            {"id": "DONATION-1"}
        )

    def test_valid_collection_point_is_registered(self):
        event = self.make_event("POST", {
            "name": "Guntur Community Center",
            "location": "Guntur",
        }, path="/collection-points")

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(
            result["message"],
            "Collection point registered successfully"
        )

        self.mock_table.put_item.assert_called_once()

        saved_item = self.mock_table.put_item.call_args.kwargs["Item"]

        self.assertEqual(saved_item["record_type"], "collection_point")
        self.assertEqual(saved_item["name"], "Guntur Community Center")
        self.assertEqual(saved_item["location"], "Guntur")
        self.assertIn("id", saved_item)
        self.assertIn("created_at", saved_item)
        self.assertEqual(saved_item["blankets_available"], 0)
        self.assertEqual(saved_item["jackets_available"], 0)

    def test_collection_point_without_name_is_rejected(self):
        event = self.make_event("POST", {
            "location": "Guntur",
        }, path="/collection-points")

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 400)
        self.assertEqual(result["error"], "name is required")
        self.mock_table.put_item.assert_not_called()

    def test_collection_points_can_be_retrieved(self):
        self.mock_table.scan.return_value = {
            "Items": [
                {
                    "id": "CP-1",
                    "record_type": "collection_point",
                    "name": "Guntur Community Center",
                    "location": "Guntur",
                    "created_at": "2026-12-19T10:00:00+00:00",
                }
            ]
        }

        event = self.make_event(
            "GET",
            path="/collection-points"
        )

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(result["count"], 1)
        self.assertEqual(
            result["collection_points"][0]["name"],
            "Guntur Community Center"
        )
        self.assertEqual(
            result["collection_points"][0]["blankets_available"], 0
        )
        self.assertEqual(
            result["collection_points"][0]["jackets_available"], 0
        )

    def test_donation_listing_excludes_other_record_types(self):
        self.mock_table.scan.return_value = {
            "Items": [
                {
                    "id": "DONATION-1",
                    "item_type": "blanket",
                    "quantity": 2,
                    "created_at": "2026-12-19T10:00:00+00:00",
                },
                {
                    "id": "CP-1",
                    "record_type": "collection_point",
                    "name": "Guntur Community Center",
                    "location": "Guntur",
                    "created_at": "2026-12-19T11:00:00+00:00",
                },
            ]
        }

        response = app.handler(self.make_event("GET"), None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["donations"][0]["id"], "DONATION-1")


    def test_inventory_can_be_received_at_collection_point(self):
        event = self.make_event("POST", {
            "collection_point_id": "CP-1",
            "item_type": "blanket",
            "quantity": 5,
        }, path="/collection-points/inventory")

        self.mock_table.get_item.return_value = {
            "Item": {
                "id": "CP-1",
                "record_type": "collection_point",
            }
        }

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(
            result["message"],
            "Inventory received successfully"
        )

        transaction = self.mock_dynamodb_client.transact_write_items

        transaction.assert_called_once()

        self.mock_table.get_item.assert_called_once_with(
            Key={"id": "CP-1"},
            ConsistentRead=True,
        )

        operations = transaction.call_args.kwargs["TransactItems"]

        self.assertEqual(len(operations), 2)
        self.assertIn("Update", operations[0])
        self.assertIn("Put", operations[1])




    def test_available_donation_can_be_claimed(self):
        event = self.make_event("POST", {
            "donation_id": "DON-1",
            "volunteer_name": "Praveen",
        }, path="/donations/claim")

        self.mock_table.get_item.return_value = {
            "Item": {
                "id": "DON-1",
                "record_type": "donation",
                "status": "available",
            }
        }

        self.mock_table.update_item.return_value = {
            "Attributes": {
                "id": "DON-1",
                "status": "claimed",
                "claimed_by": "Praveen",
            }
        }

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(
            result["message"],
            "Pickup claimed successfully"
        )

        self.mock_table.update_item.assert_called_once()

        values = self.mock_table.update_item.call_args.kwargs[
            "ExpressionAttributeValues"
        ]

        self.assertEqual(values[":volunteer_name"], "Praveen")
        self.assertEqual(values[":claimed"], "claimed")

    def test_second_volunteer_cannot_claim_already_claimed_donation(self):
        event = self.make_event("POST", {
            "donation_id": "DON-1",
            "volunteer_name": "Volunteer B",
        }, path="/donations/claim")

        self.mock_table.get_item.return_value = {
            "Item": {
                "id": "DON-1",
                "record_type": "donation",
                "status": "available",
            }
        }

        self.mock_table.update_item.side_effect = (
            app.botocore.exceptions.ClientError(
                {
                    "Error": {
                        "Code": "ConditionalCheckFailedException",
                        "Message": "Donation already claimed",
                    }
                },
                "UpdateItem",
            )
        )

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 409)
        self.assertIn("already claimed", result["error"])

    def test_claiming_volunteer_can_complete_pickup(self):
        event = self.make_event("POST", {
            "donation_id": "DON-1",
            "volunteer_name": "Praveen",
        }, path="/donations/collect")

        self.mock_table.get_item.return_value = {
            "Item": {
                "id": "DON-1",
                "record_type": "donation",
                "status": "claimed",
                "claimed_by": "Praveen",
            }
        }

        self.mock_table.update_item.return_value = {
            "Attributes": {
                "id": "DON-1",
                "status": "collected",
                "claimed_by": "Praveen",
            }
        }

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(
            result["message"],
            "Pickup marked as collected successfully"
        )

        self.mock_table.update_item.assert_called_once()

    def test_different_volunteer_cannot_complete_pickup(self):
        event = self.make_event("POST", {
            "donation_id": "DON-1",
            "volunteer_name": "Volunteer B",
        }, path="/donations/collect")

        self.mock_table.get_item.return_value = {
            "Item": {
                "id": "DON-1",
                "record_type": "donation",
                "status": "claimed",
                "claimed_by": "Volunteer A",
            }
        }

        response = app.handler(event, None)
        result = json.loads(response["body"])

        self.assertEqual(response["statusCode"], 403)
        self.assertIn("Only the claiming volunteer", result["error"])

        self.mock_table.update_item.assert_not_called()


if __name__ == "__main__":
    unittest.main()
