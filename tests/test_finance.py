import csv
from decimal import Decimal as D, localcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from export import export_schedule
from finance import (
    CalculationError, calculate_goal, calculate_loan, calculate_savings,
    parse_decimal, parse_months,
)


class InputTests(unittest.TestCase):
    def test_decimal_comma_and_dot(self):
        self.assertEqual(parse_decimal(' 1250,50 ', 'Сумма'), D('1250.50'))
        self.assertEqual(parse_decimal('0.0001', 'Ставка'), D('0.0001'))

    def test_bad_decimal(self):
        for value in ('', 'abc', 'NaN', 'Infinity', '1e10', '1 000', '1,2.3', '9' * 41):
            with self.subTest(value=value), self.assertRaises(CalculationError):
                parse_decimal(value, 'Сумма')

    def test_months(self):
        self.assertEqual(parse_months('600'), 600)
        for value in ('0', '601', '-1', '1.5', '12.0', 'abc', ''):
            with self.subTest(value=value), self.assertRaises(CalculationError):
                parse_months(value)

    def test_bad_amount_and_rate(self):
        for amount in (D('-1'), D('NaN'), D('Infinity'), D('1.001'), D('1000000000.01'), 10):
            with self.subTest(amount=amount), self.assertRaises(CalculationError):
                calculate_loan(amount, D('12'), 12)
        for rate in (D('-1'), D('100.01'), D('NaN'), D('0.00001'), 12):
            with self.subTest(rate=rate), self.assertRaises(CalculationError):
                calculate_savings(D('100'), D('0'), rate, 12)
        with self.assertRaises(CalculationError):
            calculate_loan(D('0'), D('12'), 12)
        with self.assertRaises(CalculationError):
            calculate_goal(D('0'), D('0'), D('0'), 12)
        for months in (True, 1.5, 0, 601):
            with self.assertRaises(CalculationError):
                calculate_savings(D('0'), D('1'), D('0'), months)


class LoanTests(unittest.TestCase):
    def test_zero_rate(self):
        result = calculate_loan(D('1200'), D('0'), 12)
        self.assertEqual(result.monthly_payment, D('100.00'))
        self.assertEqual(result.total, D('1200.00'))
        self.assertEqual(result.overpayment, D('0.00'))

    def test_one_month(self):
        result = calculate_loan(D('100'), D('12'), 1)
        self.assertEqual(result.total, D('101.00'))
        self.assertEqual(result.rows[0].balance, D('0.00'))

    def test_typical_and_schedule_invariants(self):
        result = calculate_loan(D('100000'), D('12'), 12)
        self.assertEqual(result.monthly_payment, D('8884.88'))
        self.assertEqual(len(result.rows), 12)
        self.assertEqual(result.rows[-1].balance, D('0.00'))
        self.assertEqual(sum(row.payment for row in result.rows), result.total)
        self.assertEqual(sum(row.interest for row in result.rows), result.overpayment)
        balance = D('100000')
        for row in result.rows:
            self.assertEqual(balance + row.interest - row.payment, row.balance)
            self.assertGreaterEqual(row.balance, 0)
            balance = row.balance

    def test_last_payment_adjustment(self):
        result = calculate_loan(D('100'), D('0'), 3)
        self.assertEqual([row.payment for row in result.rows], [D('33.33'), D('33.33'), D('33.34')])

    def test_tiny_loan(self):
        result = calculate_loan(D('0.01'), D('0'), 600)
        self.assertEqual(result.total, D('0.01'))
        self.assertEqual(len(result.rows), 1)


class SavingsTests(unittest.TestCase):
    def test_zero_rate(self):
        result = calculate_savings(D('1000'), D('100'), D('0'), 12)
        self.assertEqual(result.final_balance, D('2200.00'))
        self.assertEqual(result.interest, 0)

    def test_compound_interest(self):
        result = calculate_savings(D('1000'), D('0'), D('12'), 2)
        self.assertEqual(result.final_balance, D('1020.10'))
        self.assertEqual(result.interest, D('20.10'))

    def test_contribution_timing(self):
        result = calculate_savings(D('1000'), D('100'), D('12'), 2)
        self.assertEqual(result.rows[0].balance, D('1110.00'))
        self.assertEqual(result.rows[1].interest, D('11.10'))
        self.assertEqual(result.final_balance, D('1221.10'))
        self.assertEqual(result.contributed, D('1200.00'))

    def test_monthly_rounding(self):
        result = calculate_savings(D('1.50'), D('0'), D('12'), 1)
        self.assertEqual(result.interest, D('0.02'))

    def test_zero_and_extreme_bounds(self):
        self.assertEqual(calculate_savings(D('0'), D('0'), D('100'), 600).final_balance, 0)
        result = calculate_savings(D('1000000000'), D('1000000000'), D('100'), 600)
        self.assertTrue(result.final_balance.is_finite())
        self.assertEqual(len(result.rows), 600)
        with localcontext() as context:
            context.prec = 60
            self.assertEqual(result.final_balance, result.contributed + result.interest)


class GoalTests(unittest.TestCase):
    def test_zero_rate_rounds_up(self):
        result = calculate_goal(D('100'), D('0'), D('0'), 3)
        self.assertEqual(result.monthly_contribution, D('33.34'))
        self.assertEqual(result.forecast.final_balance, D('100.02'))

    def test_goal_already_reached(self):
        result = calculate_goal(D('100'), D('120'), D('0'), 12)
        self.assertEqual(result.monthly_contribution, 0)

    def test_interest_alone_reaches_goal(self):
        result = calculate_goal(D('101'), D('100'), D('12'), 1)
        self.assertEqual(result.monthly_contribution, 0)

    def test_minimal_contribution_with_interest(self):
        for rate, months in ((D('10'), 24), (D('0.0001'), 600), (D('100'), 120)):
            with self.subTest(rate=rate):
                result = calculate_goal(D('200000'), D('50000'), rate, months)
                self.assertGreaterEqual(result.forecast.final_balance, D('200000'))
                if result.monthly_contribution > 0:
                    lower = calculate_savings(D('50000'), result.monthly_contribution - D('0.01'), rate, months)
                    self.assertLess(lower.final_balance, D('200000'))


class ExportTests(unittest.TestCase):
    def test_csv_contents(self):
        result = calculate_loan(D('100'), D('0'), 3)
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'график.csv'
            export_schedule(path, result.rows)
            with path.open(encoding='utf-8-sig', newline='') as stream:
                rows = list(csv.reader(stream, delimiter=';'))
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[-1], ['3', '33.34', '0.00', '0.00'])

    def test_missing_directory(self):
        with TemporaryDirectory() as directory, self.assertRaises(OSError):
            export_schedule(Path(directory) / 'missing' / 'data.csv', ())


if __name__ == '__main__':
    unittest.main()
