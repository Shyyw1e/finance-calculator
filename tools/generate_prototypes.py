"""Генерирует редактируемые прототипы draw.io и PNG. Для PNG нужен Pillow."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import MODES
from finance import calculate_loan, calculate_savings, calculate_goal
from decimal import Decimal as D

FONT_PATH = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
# На других ОС можно передать путь к шрифту первым аргументом.
if len(sys.argv) > 1:
    FONT_PATH = sys.argv[1]

mxfile = ET.Element('mxfile', host='app.diagrams.net', type='device')


def screen(name, width, height):
    page = ET.SubElement(mxfile, 'diagram', id=name, name=name)
    model = ET.SubElement(page, 'mxGraphModel', grid='1', gridSize='10', page='1',
                          pageWidth=str(width), pageHeight=str(height))
    root = ET.SubElement(model, 'root')
    ET.SubElement(root, 'mxCell', id='0')
    ET.SubElement(root, 'mxCell', id='1', parent='0')
    return root, Image.new('RGB', (width, height), '#f3f5f9')


counter = 0


def element(root, picture, text, x, y, width, height, fill='none', color='#183154',
            size=14, border='none', bold=False, align='left'):
    global counter
    counter += 1
    style = (f'rounded=0;whiteSpace=wrap;html=0;fillColor={fill};strokeColor={border};'
             f'fontColor={color};fontSize={size};fontFamily=DejaVu Sans;'
             f'fontStyle={1 if bold else 0};align={align};verticalAlign=middle;spacing=10;')
    cell = ET.SubElement(root, 'mxCell', id=f'n{counter}', value=text, style=style,
                         vertex='1', parent='1')
    ET.SubElement(cell, 'mxGeometry', x=str(x), y=str(y), width=str(width),
                  height=str(height), **{'as': 'geometry'})
    draw = ImageDraw.Draw(picture)
    if fill != 'none':
        draw.rectangle((x, y, x + width, y + height), fill=fill)
    if border != 'none':
        draw.rectangle((x, y, x + width, y + height), outline=border, width=1)
    font = ImageFont.truetype(FONT_PATH, size)
    if text:
        box = draw.multiline_textbbox((0, 0), text, font=font, spacing=7)
        top = y + (height - (box[3] - box[1])) / 2 - box[1]
        left = x + 10 if align == 'left' else x + (width - (box[2] - box[0])) / 2
        draw.multiline_text((left, top), text, font=font, fill=color, spacing=7, align=align)


def fmt(value):
    return f'{value:,.2f}'.replace(',', ' ').replace('.', ',')


for mode, (title, fields) in MODES.items():
    root, image = screen(title, 1080, 740)
    element(root, image, 'Финансовый калькулятор                                      —   □   ×', 0, 0, 1080, 32, '#183154', 'white', 14)
    element(root, image, 'Файл        Расчёт        Настройки        Справка', 0, 32, 1080, 32, 'white', size=14)
    element(root, image, 'Финансовый калькулятор', 24, 80, 800, 44, size=28, bold=True)
    element(root, image, 'Кредит, вклад и план накоплений · суммы в рублях', 24, 125, 950, 30, color='#53627a')
    for i, key in enumerate(MODES):
        text = MODES[key][0]
        element(root, image, text, 24 + i * 245, 175, 240, 40,
                '#275ed8' if key == mode else '#e3e9f2', 'white' if key == mode else '#183154', align='center')
    element(root, image, '', 24, 215, 1032, 455, 'white', border='#cdd5e1')
    element(root, image, 'Параметры расчёта', 40, 232, 280, 35, bold=True, size=16)
    for i, (_key, label, default) in enumerate(fields):
        y = 280 + i * 65
        element(root, image, label, 40, y, 280, 25)
        element(root, image, default, 50, y + 28, 255, 30, '#f8fafc', border='#aab8ca')
    button_y = 280 + len(fields) * 65 + 16
    element(root, image, 'Рассчитать', 50, button_y, 255, 36, '#275ed8', 'white', align='center')
    element(root, image, 'Очистить', 50, button_y + 44, 255, 32, '#e3e9f2', align='center')
    if mode == 'loan':
        result = calculate_loan(D('100000'), D('12'), 12)
        summary = f'Обычный платёж: {fmt(result.monthly_payment)} ₽\nВсего выплат: {fmt(result.total)} ₽\nПереплата: {fmt(result.overpayment)} ₽'
        rows = result.rows
    elif mode == 'savings':
        result = calculate_savings(D('100000'), D('5000'), D('12'), 12)
        summary = f'Итоговая сумма: {fmt(result.final_balance)} ₽\nВнесено: {fmt(result.contributed)} ₽\nДоход по процентам: {fmt(result.interest)} ₽'
        rows = result.rows
    else:
        result = calculate_goal(D('200000'), D('50000'), D('10'), 24)
        summary = f'Ежемесячный взнос: {fmt(result.monthly_contribution)} ₽\nПрогноз накоплений: {fmt(result.forecast.final_balance)} ₽\nДоход по процентам: {fmt(result.forecast.interest)} ₽'
        rows = result.forecast.rows
    element(root, image, summary, 355, 235, 670, 110, '#eef3ff', size=17)
    element(root, image, 'Помесячный график', 355, 355, 630, 30, bold=True)
    positions = [355, 440, 640, 825]
    widths = [85, 200, 185, 200]
    for x, w, heading in zip(positions, widths, ('Месяц', 'Платёж / взнос, ₽', 'Проценты, ₽', 'Остаток, ₽')):
        element(root, image, heading, x, 390, w, 38, '#e3e9f2', size=13)
    for index, row in enumerate(rows[:5]):
        for x, w, value in zip(positions, widths, (str(row.month), fmt(row.payment), fmt(row.interest), fmt(row.balance))):
            element(root, image, value, x, 428 + index * 34, w, 34, 'white' if index % 2 else '#f7f9fc', size=13)
    element(root, image, 'Сохранить график CSV…', 760, 615, 265, 36, '#e3e9f2', align='center')
    element(root, image, 'Модель с фиксированной ставкой, без комиссий, налогов и инфляции.', 24, 680, 1030, 25, size=13, color='#53627a')
    element(root, image, 'Расчёт выполнен. Размер окна можно изменить через меню «Настройки».', 24, 710, 1030, 22, size=13)
    image.save(ROOT / 'docs' / f'prototype_{mode}.png')

root, image = screen('Настройки размера окна', 620, 370)
element(root, image, 'Размер окна                                               ×', 0, 0, 620, 36, '#183154', 'white', 15)
element(root, image, 'Ширина, px', 30, 65, 200, 35)
element(root, image, '1080', 260, 65, 280, 35, 'white', border='#aab8ca')
element(root, image, 'Высота, px', 30, 115, 200, 35)
element(root, image, '740', 260, 115, 280, 35, 'white', border='#aab8ca')
element(root, image, 'Минимум 860 × 700; максимум — размер экрана.', 30, 170, 550, 35, size=14)
element(root, image, '☑ Разрешить изменение размера мышью', 30, 218, 550, 35, size=14)
element(root, image, 'Отмена', 290, 292, 120, 40, '#e3e9f2', align='center')
element(root, image, 'Применить', 425, 292, 150, 40, '#275ed8', 'white', align='center')
image.save(ROOT / 'docs' / 'prototype_settings.png')
ET.indent(mxfile)
(ROOT / 'docs' / 'prototypes.drawio').write_text(ET.tostring(mxfile, encoding='unicode'), encoding='utf-8')
print('Созданы 4 страницы draw.io и 4 PNG-прототипа.')
