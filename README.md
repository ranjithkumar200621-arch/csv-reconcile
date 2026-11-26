# CSV Reconcile

A Python CLI that compares an orders export with a payments export and produces an auditable JSON discrepancy report. It handles split payments, missing records, duplicate IDs, and amount mismatches using exact decimal arithmetic.

## Run

Requires Python 3.10+ with no third party packages.

```bash
python reconcile.py examples/orders.csv examples/payments.csv
python reconcile.py examples/orders.csv examples/payments.csv --output report.json
```

Exit code 0 means all records reconcile, 1 means discrepancies were found, and 2 means an input error. The example intentionally contains an underpaid order, an unpaid order, and a payment without an order.

## Input format

Orders need `order_id,amount`. Payments need `payment_id,order_id,amount`. One order may have multiple payments. Amounts are nonnegative decimal values with two decimal places. Duplicate IDs are reported with their line numbers. Files are read as UTF-8, including UTF-8 BOM exports.

## Verify

```bash
python -m unittest -v
```

The tests cover split payments, missing records, mismatches, duplicate IDs, and invalid amounts.
