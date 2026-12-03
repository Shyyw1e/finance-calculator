"""Чистые расчёты; ставки номинальные годовые, период — календарный месяц."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
import re

CENT = Decimal('0.01')
MAX_AMOUNT = Decimal('1000000000')


class CalculationError(ValueError):
    """Введённые параметры не соответствуют правилам калькулятора."""


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_decimal(text: str, label: str) -> Decimal:
    value = text.strip().replace(',', '.')
    if len(value) > 40 or not re.fullmatch(r'[+-]?[0-9]+(?:\.[0-9]+)?', value):
        raise CalculationError(f'{label}: введите число, например 1250,50')
    return Decimal(value)


def parse_months(text: str) -> int:
    value = text.strip()
    if not re.fullmatch(r'[0-9]{1,3}', value):
        raise CalculationError('Срок: введите целое число месяцев от 1 до 600')
    months = int(value)
    check_months(months)
    return months


def check_months(months: int):
    if type(months) is not int or not 1 <= months <= 600:
        raise CalculationError('Срок должен быть от 1 до 600 месяцев')


def check_amount(value: Decimal, label: str, positive: bool = False):
    if (not isinstance(value, Decimal) or not value.is_finite()
            or value < 0 or value > MAX_AMOUNT
            or value.as_tuple().exponent < -2 or (positive and value == 0)):
        lower = '0,01' if positive else '0'
        raise CalculationError(f'{label}: от {lower} до 1 000 000 000, не более 2 знаков после запятой')


def check_rate(rate: Decimal):
    if (not isinstance(rate, Decimal) or not rate.is_finite() or not 0 <= rate <= 100
            or rate.as_tuple().exponent < -4):
        raise CalculationError('Ставка: от 0 до 100 % годовых, не более 4 знаков после запятой')


@dataclass(frozen=True)
class ScheduleRow:
    month: int
    payment: Decimal
    interest: Decimal
    balance: Decimal


@dataclass(frozen=True)
class LoanResult:
    monthly_payment: Decimal
    total: Decimal
    overpayment: Decimal
    rows: tuple[ScheduleRow, ...]


@dataclass(frozen=True)
class SavingsResult:
    final_balance: Decimal
    contributed: Decimal
    interest: Decimal
    rows: tuple[ScheduleRow, ...]


@dataclass(frozen=True)
class GoalResult:
    monthly_contribution: Decimal
    forecast: SavingsResult


def calculate_loan(principal: Decimal, annual_rate: Decimal, months: int) -> LoanResult:
    check_amount(principal, 'Сумма кредита', positive=True)
    check_rate(annual_rate)
    check_months(months)
    with localcontext() as context:
        context.prec = 60
        rate = annual_rate / 1200
        raw_payment = principal / months if rate == 0 else principal * rate / (1 - (1 + rate) ** -months)
        regular = max(CENT, money(raw_payment))
        balance = principal
        rows = []
        for month in range(1, months + 1):
            interest = money(balance * rate)
            payment = balance + interest if month == months else min(regular, balance + interest)
            balance = money(balance + interest - payment)
            rows.append(ScheduleRow(month, payment, interest, balance))
            if balance == 0:
                break
        total = sum((row.payment for row in rows), Decimal('0'))
        return LoanResult(regular, money(total), money(total - principal), tuple(rows))


def _project(initial: Decimal, contribution: Decimal, rate: Decimal, months: int,
             keep_rows: bool = True) -> SavingsResult:
    """Внутренний расчёт после проверки входов; проценты перед взносом в конце месяца."""
    balance = initial
    rows = []
    for month in range(1, months + 1):
        interest = money(balance * rate)
        balance = money(balance + interest + contribution)
        if keep_rows:
            rows.append(ScheduleRow(month, contribution, interest, balance))
    contributed = money(initial + contribution * months)
    return SavingsResult(balance, contributed, money(balance - contributed), tuple(rows))


def calculate_savings(initial: Decimal, contribution: Decimal, annual_rate: Decimal,
                      months: int) -> SavingsResult:
    check_amount(initial, 'Начальная сумма')
    check_amount(contribution, 'Ежемесячный взнос')
    check_rate(annual_rate)
    check_months(months)
    with localcontext() as context:
        context.prec = 60
        return _project(initial, contribution, annual_rate / 1200, months)


def calculate_goal(target: Decimal, initial: Decimal, annual_rate: Decimal,
                   months: int) -> GoalResult:
    check_amount(target, 'Целевая сумма', positive=True)
    check_amount(initial, 'Начальная сумма')
    check_rate(annual_rate)
    check_months(months)
    with localcontext() as context:
        context.prec = 60
        rate = annual_rate / 1200
        # Целые копейки: ищем минимальный взнос, достигающий цели в той же
        # модели округления, что и вклад. Нулевая ставка обрабатывается также.
        low, high = 0, int(target / CENT)
        while low < high:
            middle = (low + high) // 2
            forecast = _project(initial, Decimal(middle) * CENT, rate, months, keep_rows=False)
            if forecast.final_balance >= target:
                high = middle
            else:
                low = middle + 1
        contribution = Decimal(low) * CENT
        return GoalResult(contribution, _project(initial, contribution, rate, months))
