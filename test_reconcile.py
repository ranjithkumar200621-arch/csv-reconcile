import tempfile
import unittest
from pathlib import Path
from reconcile import InputError, reconcile


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def files(self, orders, payments):
        left = self.root / 'orders.csv'
        right = self.root / 'payments.csv'
        left.write_text('order_id,amount\n' + orders)
        right.write_text('payment_id,order_id,amount\n' + payments)
        return left, right

    def test_split_payments_match_exactly(self):
        paths = self.files('A,12.30\n', 'P1,A,2.10\nP2,A,10.20\n')
        self.assertEqual(reconcile(*paths)['issues'], [])

    def test_missing_and_mismatched_records(self):
        paths = self.files('A,10.00\nB,5.00\n', 'P1,A,8.00\nP2,C,2.00\n')
        kinds = {item['type'] for item in reconcile(*paths)['issues']}
        self.assertEqual(kinds, {'amount_mismatch', 'order_without_payment', 'payment_without_order'})

    def test_duplicates_reported(self):
        paths = self.files('A,5.00\nA,5.00\n', 'P1,A,5.00\nP1,A,5.00\n')
        kinds = {item['type'] for item in reconcile(*paths)['issues']}
        self.assertEqual(kinds, {'duplicate_order_id', 'duplicate_payment_id'})

    def test_malformed_row_is_rejected(self):
        paths = self.files('A,1.00,unexpected\n', '')
        with self.assertRaisesRegex(InputError, 'malformed CSV row'):
            reconcile(*paths)

    def test_extra_precision_is_rejected(self):
        paths = self.files('A,1.234\n', '')
        with self.assertRaisesRegex(InputError, 'at most two decimal places'):
            reconcile(*paths)

    def test_invalid_amount_has_location(self):
        paths = self.files('A,NaN\n', '')
        with self.assertRaisesRegex(InputError, 'orders.csv:2'):
            reconcile(*paths)


if __name__ == '__main__':
    unittest.main()
