"""Reconcile order and payment CSV exports with an auditable report."""
import argparse
import csv
import json
import io
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path


class InputError(ValueError):
    pass


def load_csv(path, required):
    with path.open(newline='', encoding='utf-8-sig') as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise InputError(f'{path}: expected columns {", ".join(sorted(required))}')
        rows = list(reader)
        for line, row in enumerate(rows, 2):
            if None in row or any(value is None for value in row.values()):
                raise InputError(f'{path}:{line}: malformed CSV row')
        return rows


def money(value, path, line):
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError):
        raise InputError(f'{path}:{line}: invalid amount {value!r}') from None
    try:
        valid = amount.is_finite() and amount >= 0 and amount == amount.quantize(Decimal('0.01'))
    except InvalidOperation:
        valid = False
    if not valid:
        raise InputError(f'{path}:{line}: amount must be finite, nonnegative, and have at most two decimal places')
    return amount


def reconcile(orders_path, payments_path):
    orders = load_csv(orders_path, {'order_id', 'amount'})
    payments = load_csv(payments_path, {'payment_id', 'order_id', 'amount'})
    issues = []
    order_counts = Counter(row['order_id'].strip() for row in orders)
    payment_counts = Counter(row['payment_id'].strip() for row in payments)
    order_amounts = {}
    payment_amounts = {}

    for line, row in enumerate(orders, 2):
        order_id = row['order_id'].strip()
        if not order_id:
            raise InputError(f'{orders_path}:{line}: empty order_id')
        amount = money(row['amount'], orders_path, line)
        if order_counts[order_id] > 1:
            issues.append({'type': 'duplicate_order_id', 'order_id': order_id, 'line': line})
        else:
            order_amounts[order_id] = amount

    for line, row in enumerate(payments, 2):
        payment_id = row['payment_id'].strip()
        order_id = row['order_id'].strip()
        if not payment_id or not order_id:
            raise InputError(f'{payments_path}:{line}: empty payment_id or order_id')
        amount = money(row['amount'], payments_path, line)
        if payment_counts[payment_id] > 1:
            issues.append({'type': 'duplicate_payment_id', 'payment_id': payment_id, 'line': line})
        else:
            payment_amounts[order_id] = payment_amounts.get(order_id, Decimal('0')) + amount

    for order_id in sorted(order_amounts.keys() | payment_amounts.keys()):
        if order_id not in order_amounts:
            issues.append({'type': 'payment_without_order', 'order_id': order_id})
        elif order_id not in payment_amounts:
            issues.append({'type': 'order_without_payment', 'order_id': order_id})
        elif order_amounts[order_id] != payment_amounts[order_id]:
            issues.append({'type': 'amount_mismatch', 'order_id': order_id,
                           'order_amount': str(order_amounts[order_id]),
                           'payment_amount': str(payment_amounts[order_id])})
    return {'orders': len(orders), 'payments': len(payments), 'issues': issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('orders', type=Path)
    parser.add_argument('payments', type=Path)
    parser.add_argument('--output', type=Path, help='write report to this file')
    parser.add_argument('--format', choices=['json', 'csv'], default='json')
    args = parser.parse_args()
    try:
        report = reconcile(args.orders, args.payments)
    except (InputError, OSError) as exc:
        parser.error(str(exc))
    if args.format == 'csv':
        buffer = io.StringIO()
        fields = ['type', 'order_id', 'payment_id', 'line', 'order_amount', 'payment_amount']
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report['issues'])
        rendered = buffer.getvalue().rstrip('\n')
    else:
        rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(rendered + '\n', encoding='utf-8')
    else:
        print(rendered)
    raise SystemExit(1 if report['issues'] else 0)


if __name__ == '__main__':
    main()
