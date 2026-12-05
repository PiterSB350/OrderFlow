import copy
from datetime import datetime, timedelta
import unittest

from orders import cancel_order, requires_manual_refund

BASE_CREATED_AT = datetime(2026, 11, 28, 12, 0, 0)


def make_order(status="PAID", payment_method="CARD", created_at=None):
    actual_created_at = created_at if created_at is not None else BASE_CREATED_AT
    return {
        "id": "ORD-0001",
        "customer_id": "CUS-001",
        "created_at": actual_created_at.isoformat(timespec="seconds"),
        "status": status,
        "payment_method": payment_method,
        "items": [{"product_id": "PRD-001", "quantity": 2, "unit_price": 50.0}],
        "total": 100.0,
    }


class TestCancelOrder(unittest.TestCase):
    def setUp(self):
        self.base_time = BASE_CREATED_AT

    def test_paid_exact_30_minutes_allowed(self):
        order = make_order(status="PAID", payment_method="CARD")
        now = self.base_time + timedelta(minutes=30)

        refund_required = cancel_order(order, current_time=now)

        self.assertEqual(order["status"], "CANCELLED")
        self.assertTrue(refund_required)

    def test_paid_30_minutes_1_second_rejected(self):
        order = make_order(status="PAID", payment_method="CARD")
        snapshot = copy.deepcopy(order)
        now = self.base_time + timedelta(minutes=30, seconds=1)

        with self.assertRaises(ValueError):
            cancel_order(order, current_time=now)

        self.assertEqual(order, snapshot)

    def test_processing_exact_15_minutes_allowed(self):
        order = make_order(status="PROCESSING", payment_method="TRANSFER")
        now = self.base_time + timedelta(minutes=15)

        refund_required = cancel_order(order, current_time=now)

        self.assertEqual(order["status"], "CANCELLED")
        self.assertTrue(refund_required)

    def test_processing_15_minutes_1_second_rejected(self):
        order = make_order(status="PROCESSING", payment_method="TRANSFER")
        snapshot = copy.deepcopy(order)
        now = self.base_time + timedelta(minutes=15, seconds=1)

        with self.assertRaises(ValueError):
            cancel_order(order, current_time=now)

        self.assertEqual(order, snapshot)

    def test_paid_and_processing_below_limit_allowed(self):
        paid_order = make_order(status="PAID", payment_method="CARD")
        processing_order = make_order(status="PROCESSING", payment_method="TRANSFER")

        self.assertTrue(
            cancel_order(paid_order, current_time=self.base_time + timedelta(minutes=29, seconds=59))
        )
        self.assertEqual(paid_order["status"], "CANCELLED")

        self.assertTrue(
            cancel_order(
                processing_order,
                current_time=self.base_time + timedelta(minutes=14, seconds=59),
            )
        )
        self.assertEqual(processing_order["status"], "CANCELLED")

    def test_new_allowed_even_after_one_month(self):
        order = make_order(status="NEW", payment_method="CARD")
        now = self.base_time + timedelta(days=30)

        refund_required = cancel_order(order, current_time=now)

        self.assertEqual(order["status"], "CANCELLED")
        self.assertTrue(refund_required)

    def test_cash_on_delivery_returns_false_on_success(self):
        order = make_order(status="NEW", payment_method="CASH_ON_DELIVERY")

        refund_required = cancel_order(order, current_time=self.base_time + timedelta(minutes=5))

        self.assertEqual(order["status"], "CANCELLED")
        self.assertFalse(refund_required)

    def test_shipped_rejected_with_status_reason_and_unchanged_order(self):
        order = make_order(status="SHIPPED")
        snapshot = copy.deepcopy(order)

        with self.assertRaises(ValueError) as cm:
            cancel_order(order, current_time=self.base_time)

        self.assertIn("SHIPPED", str(cm.exception))
        self.assertEqual(order, snapshot)

    def test_delivered_rejected_with_status_reason_and_unchanged_order(self):
        order = make_order(status="DELIVERED")
        snapshot = copy.deepcopy(order)

        with self.assertRaises(ValueError) as cm:
            cancel_order(order, current_time=self.base_time)

        self.assertIn("DELIVERED", str(cm.exception))
        self.assertEqual(order, snapshot)

    def test_cancelled_rejected_with_status_reason_and_unchanged_order(self):
        order = make_order(status="CANCELLED")
        snapshot = copy.deepcopy(order)

        with self.assertRaises(ValueError) as cm:
            cancel_order(order, current_time=self.base_time)

        self.assertIn("CANCELLED", str(cm.exception))
        self.assertEqual(order, snapshot)

    def test_none_order_raises_value_error(self):
        with self.assertRaises(ValueError):
            cancel_order(None, current_time=self.base_time)

    def test_unknown_status_raises_value_error_and_keeps_order(self):
        order = make_order(status="UNKNOWN_STATUS")
        snapshot = copy.deepcopy(order)

        with self.assertRaises(ValueError) as cm:
            cancel_order(order, current_time=self.base_time)

        self.assertIn("UNKNOWN_STATUS", str(cm.exception))
        self.assertEqual(order, snapshot)

    def test_corrupted_created_at_raises_value_error_and_keeps_order(self):
        order = make_order(status="PAID")
        order["created_at"] = "niepoprawna-data"
        snapshot = copy.deepcopy(order)

        with self.assertRaises(ValueError):
            cancel_order(order, current_time=self.base_time + timedelta(minutes=10))

        self.assertEqual(order, snapshot)


class TestRequiresManualRefund(unittest.TestCase):
    def test_card_requires_manual_refund(self):
        self.assertTrue(requires_manual_refund("CARD"))

    def test_transfer_requires_manual_refund(self):
        self.assertTrue(requires_manual_refund("TRANSFER"))

    def test_cash_on_delivery_does_not_require_manual_refund(self):
        self.assertFalse(requires_manual_refund("CASH_ON_DELIVERY"))

    def test_unknown_or_empty_payment_method_returns_false(self):
        self.assertFalse(requires_manual_refund("UNKNOWN"))
        self.assertFalse(requires_manual_refund(""))
        self.assertFalse(requires_manual_refund(None))