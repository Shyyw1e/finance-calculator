"""Сохраняет скриншоты реальных окон. Нужны экран, Tkinter и Pillow."""
from pathlib import Path
import sys
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import FinancialApp

app = FinancialApp()
app.geometry('1080x740+40+40')
app.update()
for index, mode in enumerate(('loan', 'savings', 'goal')):
    app.notebook.select(index)
    app.calculate_current()
    app.update()
    box = (app.winfo_rootx(), 40,
           app.winfo_rootx() + app.winfo_width(), app.winfo_rooty() + app.winfo_height())
    ImageGrab.grab(bbox=box).save(ROOT / 'docs' / f'screenshot_{mode}.png')
app.show_settings()
app.update()
dialog = app.settings_dialog
box = (dialog.winfo_rootx(), dialog.winfo_rooty(),
       dialog.winfo_rootx() + dialog.winfo_width(), dialog.winfo_rooty() + dialog.winfo_height())
ImageGrab.grab(bbox=box).save(ROOT / 'docs' / 'screenshot_settings.png')
app.destroy()
print('Сохранены скриншоты трёх режимов и диалога размера окна.')
