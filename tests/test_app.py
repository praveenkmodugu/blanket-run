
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

    def make_event(self, method, body=None):
        return {
            "httpMethod": method,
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




if __name__ == "__main__":
    unittest.main()
