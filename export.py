"""Выгрузка текущего графика расчёта в CSV без зависимости от Tkinter."""
import csv
from pathlib import Path
from finance import ScheduleRow


def export_schedule(path: str | Path, rows: tuple[ScheduleRow, ...]):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(('Месяц', 'Платёж или взнос, руб.', 'Проценты, руб.', 'Остаток, руб.'))
        for row in rows:
            writer.writerow((row.month, format(row.payment, '.2f'),
                             format(row.interest, '.2f'), format(row.balance, '.2f')))
