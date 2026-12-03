"""Точка входа: python3 main.py из папки lab3."""
import sys


def main() -> int:
    try:
        from app import FinancialApp
    except ModuleNotFoundError as exc:
        if exc.name not in ('tkinter', '_tkinter'):
            raise
        print('Не установлен Tkinter. В Ubuntu/Debian установите python3-tk '
              '(для отдельной версии Python может требоваться python3.14-tk). '
              'В Windows выберите Tcl/Tk при установке Python.', file=sys.stderr)
        return 1
    import tkinter as tk
    try:
        application = FinancialApp()
    except tk.TclError as exc:
        print(f'Не удалось открыть графическое окно: {exc}. '
              'Запустите приложение в графическом сеансе.', file=sys.stderr)
        return 1
    application.mainloop()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
