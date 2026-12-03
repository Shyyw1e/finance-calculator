"""Графический интерфейс Tkinter/ttk; вычисления вынесены в finance.py."""
from decimal import DecimalException
import logging
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from export import export_schedule
from finance import (
    CalculationError, calculate_goal, calculate_loan, calculate_savings,
    parse_decimal, parse_months,
)


MODES = {
    'loan': ('Кредит', (
        ('principal', 'Сумма кредита, ₽', '100000'),
        ('rate', 'Годовая ставка, %', '12'),
        ('months', 'Срок, месяцев', '12'),
    )),
    'savings': ('Вклад', (
        ('initial', 'Начальная сумма, ₽', '100000'),
        ('contribution', 'Взнос в конце месяца, ₽', '5000'),
        ('rate', 'Годовая ставка, %', '12'),
        ('months', 'Срок, месяцев', '12'),
    )),
    'goal': ('Цель накоплений', (
        ('target', 'Целевая сумма, ₽', '200000'),
        ('initial', 'Уже накоплено, ₽', '50000'),
        ('rate', 'Годовая ставка, %', '10'),
        ('months', 'Срок, месяцев', '24'),
    )),
}


def amount(value):
    return f'{value:,.2f}'.replace(',', ' ').replace('.', ',')


class FinancialApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Финансовый калькулятор')
        self.geometry('1080x740')
        self.minsize(860, 700)
        self.resizable(True, True)
        self.variables = {}
        self.summaries = {}
        self.trees = {}
        self.results = {}
        self.settings_dialog = None
        self.status = tk.StringVar(value='Выберите режим, заполните поля и нажмите «Рассчитать».')
        self._configure_style()
        self._build_menu()
        self._build_interface()
        self.bind('<Control-Return>', lambda _event: self.calculate_current())
        self.bind('<Control-s>', lambda _event: self.save_current())
        self.bind('<Control-l>', lambda _event: self.clear_current())
        self.bind('<F1>', lambda _event: self.show_help())

    def _configure_style(self):
        style = ttk.Style(self)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('TFrame', background='#f3f5f9')
        style.configure('TLabel', background='#f3f5f9', font=('DejaVu Sans', 10))
        style.configure('Title.TLabel', font=('DejaVu Sans', 20, 'bold'), foreground='#183154')
        style.configure('Summary.TLabel', font=('DejaVu Sans', 12), foreground='#183154')
        style.configure('TButton', padding=(12, 8))
        style.configure('Primary.TButton', foreground='white', background='#275ed8')
        style.map('Primary.TButton', background=[('active', '#1747b0')])
        style.configure('Treeview', rowheight=27, font=('DejaVu Sans', 10))
        style.configure('Treeview.Heading', font=('DejaVu Sans', 10, 'bold'))

    def _build_menu(self):
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label='Сохранить график CSV…', command=self.save_current, accelerator='Ctrl+S')
        file_menu.add_command(label='Очистить текущий расчёт', command=self.clear_current, accelerator='Ctrl+L')
        file_menu.add_separator()
        file_menu.add_command(label='Выход', command=self.destroy)
        menu.add_cascade(label='Файл', menu=file_menu)
        calculations = tk.Menu(menu, tearoff=False)
        calculations.add_command(label='Рассчитать', command=self.calculate_current, accelerator='Ctrl+Enter')
        calculations.add_separator()
        for index, (_, (title, _)) in enumerate(MODES.items()):
            calculations.add_command(label=title, command=lambda i=index: self.notebook.select(i))
        menu.add_cascade(label='Расчёт', menu=calculations)
        settings = tk.Menu(menu, tearoff=False)
        settings.add_command(label='Размер окна…', command=self.show_settings)
        menu.add_cascade(label='Настройки', menu=settings)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label='Как пользоваться', command=self.show_help, accelerator='F1')
        help_menu.add_command(label='О программе', command=self.show_about)
        menu.add_cascade(label='Справка', menu=help_menu)
        self.configure(menu=menu)

    def _build_interface(self):
        root = ttk.Frame(self, padding=22)
        root.pack(fill='both', expand=True)
        ttk.Label(root, text='Финансовый калькулятор', style='Title.TLabel').pack(anchor='w')
        ttk.Label(root, text='Кредит, вклад и план накоплений · суммы в рублях', padding=(0, 6, 0, 15)).pack(anchor='w')
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True)
        for mode, (title, fields) in MODES.items():
            frame = ttk.Frame(self.notebook, padding=18)
            self.notebook.add(frame, text=f'  {title}  ')
            frame.columnconfigure(1, weight=1)
            frame.rowconfigure(0, weight=1)
            inputs = ttk.Frame(frame)
            inputs.grid(row=0, column=0, sticky='nsw', padx=(0, 22))
            ttk.Label(inputs, text='Параметры расчёта', font=('DejaVu Sans', 12, 'bold')).pack(anchor='w', pady=(0, 14))
            self.variables[mode] = {}
            for key, label, default in fields:
                ttk.Label(inputs, text=label).pack(anchor='w', pady=(5, 3))
                variable = tk.StringVar(value=default)
                self.variables[mode][key] = variable
                entry = ttk.Entry(inputs, textvariable=variable, width=28)
                entry.pack(fill='x', pady=(0, 6), ipady=3)
                variable.trace_add('write', lambda *_args, m=mode: self._invalidate(m))
            ttk.Button(inputs, text='Рассчитать', style='Primary.TButton',
                       command=lambda m=mode: self.calculate(m)).pack(fill='x', pady=(18, 8))
            ttk.Button(inputs, text='Очистить', command=lambda m=mode: self.clear(m)).pack(fill='x')
            note = ('Аннуитетный платёж.\nПоследний платёж уточняется.' if mode == 'loan'
                    else 'Капитализация ежемесячно.\nПополнение в конце месяца.')
            ttk.Label(inputs, text=note, wraplength=250, foreground='#53627a').pack(anchor='w', pady=(20, 0))
            output = ttk.Frame(frame)
            output.grid(row=0, column=1, sticky='nsew')
            output.columnconfigure(0, weight=1)
            output.rowconfigure(2, weight=1)
            summary = tk.StringVar(value='Здесь появится результат расчёта.')
            self.summaries[mode] = summary
            label = ttk.Label(output, textvariable=summary, style='Summary.TLabel',
                              justify='left', wraplength=480)
            label.grid(row=0, column=0, sticky='ew', pady=(0, 18))
            output.bind('<Configure>', lambda event, widget=label: widget.configure(wraplength=max(200, event.width - 15)))
            ttk.Label(output, text='Помесячный график').grid(row=1, column=0, sticky='w', pady=(0, 7))
            table = ttk.Frame(output)
            table.grid(row=2, column=0, sticky='nsew')
            table.rowconfigure(0, weight=1)
            table.columnconfigure(0, weight=1)
            tree = ttk.Treeview(table, columns=('month', 'payment', 'interest', 'balance'), show='headings')
            for key, title_text, width in (
                ('month', 'Месяц', 65), ('payment', 'Платёж / взнос, ₽', 145),
                ('interest', 'Проценты, ₽', 130), ('balance', 'Остаток, ₽', 155),
            ):
                tree.heading(key, text=title_text)
                tree.column(key, width=width, minwidth=width, anchor='e', stretch=True)
            yscroll = ttk.Scrollbar(table, orient='vertical', command=tree.yview)
            xscroll = ttk.Scrollbar(table, orient='horizontal', command=tree.xview)
            tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
            tree.grid(row=0, column=0, sticky='nsew')
            yscroll.grid(row=0, column=1, sticky='ns')
            xscroll.grid(row=1, column=0, sticky='ew')
            self.trees[mode] = tree
            ttk.Button(output, text='Сохранить график CSV…', command=self.save_current).grid(row=3, column=0, sticky='e', pady=(12, 0))
        self.notebook.bind('<<NotebookTabChanged>>', lambda _event: self.status.set('Выбран режим: ' + MODES[self.current_mode()][0]))
        ttk.Label(root, text='Модель с фиксированной ставкой, без комиссий, налогов и инфляции.',
                  foreground='#53627a').pack(anchor='w', pady=(12, 4))
        ttk.Label(root, textvariable=self.status, wraplength=980).pack(anchor='w')

    def current_mode(self):
        return tuple(MODES)[self.notebook.index(self.notebook.select())]

    def _invalidate(self, mode):
        self.results.pop(mode, None)
        if mode in self.trees:
            self.trees[mode].delete(*self.trees[mode].get_children())
            self.summaries[mode].set('Параметры изменены. Нажмите «Рассчитать».')

    def calculate_current(self):
        self.calculate(self.current_mode())

    def calculate(self, mode):
        try:
            self._invalidate(mode)
            values = self.variables[mode]
            months = parse_months(values['months'].get())
            labels = {key: label for key, label, _default in MODES[mode][1]}
            parameters = {key: parse_decimal(value.get(), labels[key]) for key, value in values.items() if key != 'months'}
            rate = parameters.pop('rate')
            if mode == 'loan':
                result = calculate_loan(parameters['principal'], rate, months)
                summary = (f'Обычный платёж: {amount(result.monthly_payment)} ₽\n'
                           f'Всего выплат: {amount(result.total)} ₽\n'
                           f'Переплата: {amount(result.overpayment)} ₽')
                rows = result.rows
            elif mode == 'savings':
                result = calculate_savings(parameters['initial'], parameters['contribution'], rate, months)
                summary = (f'Итоговая сумма: {amount(result.final_balance)} ₽\n'
                           f'Внесено: {amount(result.contributed)} ₽\n'
                           f'Доход по процентам: {amount(result.interest)} ₽')
                rows = result.rows
            else:
                result = calculate_goal(parameters['target'], parameters['initial'], rate, months)
                summary = (f'Ежемесячный взнос: {amount(result.monthly_contribution)} ₽\n'
                           f'Прогноз накоплений: {amount(result.forecast.final_balance)} ₽\n'
                           f'Доход по процентам: {amount(result.forecast.interest)} ₽')
                rows = result.forecast.rows
            self.summaries[mode].set(summary)
            tree = self.trees[mode]
            for row in rows:
                tree.insert('', 'end', values=(row.month, amount(row.payment), amount(row.interest), amount(row.balance)))
            self.results[mode] = rows
            self.status.set(f'Расчёт выполнен. Строк в графике: {len(rows)}.')
        except (CalculationError, DecimalException, ValueError) as exc:
            self.status.set('Исправьте параметры расчёта.')
            messagebox.showerror('Ошибка ввода', str(exc), parent=self)

    def clear_current(self):
        self.clear(self.current_mode())

    def clear(self, mode):
        for variable in self.variables[mode].values():
            variable.set('')
        self._invalidate(mode)
        self.status.set('Поля текущего режима очищены.')

    def save_current(self):
        mode = self.current_mode()
        if mode not in self.results:
            messagebox.showinfo('Нет расчёта', 'Сначала выполните расчёт для текущей вкладки.', parent=self)
            return
        try:
            path = filedialog.asksaveasfilename(parent=self, title='Сохранить график',
                defaultextension='.csv', filetypes=[('CSV', '*.csv')], initialfile=f'{mode}_schedule.csv')
            if path:
                export_schedule(path, self.results[mode])
                self.status.set(f'График сохранён: {path}')
        except (OSError, UnicodeError, tk.TclError) as exc:
            messagebox.showerror('Ошибка сохранения', str(exc), parent=self)

    def show_settings(self):
        if self.settings_dialog is not None and self.settings_dialog.winfo_exists():
            self.settings_dialog.lift()
            return
        dialog = tk.Toplevel(self)
        self.settings_dialog = dialog
        dialog.title('Размер окна')
        dialog.resizable(False, False)
        dialog.transient(self)
        panel = ttk.Frame(dialog, padding=22)
        panel.pack(fill='both', expand=True)
        width = tk.StringVar(value=str(self.winfo_width()))
        height = tk.StringVar(value=str(self.winfo_height()))
        resize = tk.BooleanVar(value=bool(self.resizable()[0]))
        for row, (title, variable) in enumerate((('Ширина, px', width), ('Высота, px', height))):
            ttk.Label(panel, text=title).grid(row=row, column=0, sticky='w', padx=(0, 15), pady=7)
            ttk.Entry(panel, textvariable=variable, width=14).grid(row=row, column=1, pady=7)
        ttk.Label(panel, text='Минимум 860 × 700; максимум — размер экрана.').grid(row=2, column=0, columnspan=2, pady=8)
        ttk.Checkbutton(panel, text='Разрешить изменение размера мышью', variable=resize).grid(row=3, column=0, columnspan=2, sticky='w', pady=8)

        def apply():
            try:
                w, h = int(width.get()), int(height.get())
                if not 860 <= w <= self.winfo_screenwidth() or not 700 <= h <= self.winfo_screenheight():
                    raise ValueError('Размер должен быть не меньше 860 × 700 и не больше экрана.')
                self.resizable(True, True)
                self.geometry(f'{w}x{h}')
                self.resizable(resize.get(), resize.get())
                self.status.set(f'Размер окна: {w} × {h}.')
                dialog.destroy()
            except (ValueError, tk.TclError) as exc:
                messagebox.showerror('Ошибка размера', str(exc), parent=dialog)
        buttons = ttk.Frame(panel)
        buttons.grid(row=4, column=0, columnspan=2, sticky='e', pady=(12, 0))
        ttk.Button(buttons, text='Отмена', command=dialog.destroy).pack(side='left', padx=6)
        ttk.Button(buttons, text='Применить', command=apply).pack(side='left')
        dialog.bind('<Escape>', lambda _event: dialog.destroy())
        dialog.bind('<Return>', lambda _event: apply())
        dialog.wait_visibility()
        dialog.grab_set()
        dialog.focus_set()

    def show_help(self):
        messagebox.showinfo('Как пользоваться',
            '1. Выберите вкладку.\n2. Введите суммы, годовую ставку и срок в месяцах.\n'
            '3. Нажмите «Рассчитать» или Ctrl+Enter.\n'
            '4. При необходимости сохраните график через Ctrl+S.\n\n'
            'Суммы: 0–1 млрд ₽, максимум 2 десятичных знака. Кредит и цель больше нуля.\n'
            'Ставка: 0–100 %, максимум 4 десятичных знака. Срок: 1–600 месяцев.\n'
            'Дробная часть вводится через точку или запятую, без разделителей тысяч.\n'
            'Размер окна: Настройки → Размер окна.\n'
            'Кредит: ежемесячные платежи, последний уточняется до погашения долга.\n'
            'Вклад и цель: проценты начисляются до пополнения в конце месяца.', parent=self)

    def show_about(self):
        messagebox.showinfo('О программе', 'Финансовый калькулятор\nЛабораторная работа, вариант 26.\nPython · Tkinter · Decimal', parent=self)

    def report_callback_exception(self, exception_type, value, traceback):
        # Последний уровень защиты для непредвиденной ошибки обработчика.
        # Детали остаются в stderr для исправления, цикл GUI продолжает работу.
        logging.error('Ошибка обработчика GUI', exc_info=(exception_type, value, traceback))
        messagebox.showerror('Ошибка приложения',
                             'Не удалось выполнить действие. Повторите операцию.\n' + str(value), parent=self)
