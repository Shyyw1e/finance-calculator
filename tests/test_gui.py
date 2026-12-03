"""Тесты реального Tk; пропускаются, если Tkinter или экран недоступны."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import tkinter as tk
    from tkinter import ttk
    from app import FinancialApp
except ImportError:
    tk = None


@unittest.skipIf(tk is None, 'Не установлен Tkinter')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            probe = tk.Tk()
            probe.destroy()
        except tk.TclError as exc:
            raise unittest.SkipTest(f'Нет графического экрана: {exc}')

    def setUp(self):
        self.app = FinancialApp()
        self.app.update()

    def tearDown(self):
        self.app.destroy()

    def test_all_modes_and_menu(self):
        self.assertTrue(self.app.cget('menu'))
        for index, mode in enumerate(('loan', 'savings', 'goal')):
            self.app.notebook.select(index)
            self.app.calculate_current()
            self.app.update()
            self.assertIn(mode, self.app.results)
            self.assertGreater(len(self.app.trees[mode].get_children()), 0)

    def test_invalid_input_keeps_window_alive(self):
        self.app.variables['loan']['principal'].set('-100')
        with patch('app.messagebox.showerror') as error:
            self.app.calculate_current()
        error.assert_called_once()
        self.assertTrue(self.app.winfo_exists())
        self.assertNotIn('loan', self.app.results)

    def test_edits_invalidate_result_and_clear(self):
        self.app.calculate('loan')
        self.app.variables['loan']['principal'].set('200000')
        self.assertNotIn('loan', self.app.results)
        self.assertEqual(self.app.trees['loan'].get_children(), ())
        self.app.clear_current()
        self.assertTrue(all(not v.get() for v in self.app.variables['loan'].values()))

    def test_csv_export_and_failure(self):
        self.app.calculate('loan')
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'data.csv'
            with patch('app.filedialog.asksaveasfilename', return_value=str(path)):
                self.app.save_current()
            self.assertTrue(path.exists())
            with patch('app.filedialog.asksaveasfilename', return_value=str(Path(directory) / 'missing/data.csv')):
                with patch('app.messagebox.showerror') as error:
                    self.app.save_current()
                error.assert_called_once()

    def test_no_result_export(self):
        with patch('app.messagebox.showinfo') as info:
            self.app.save_current()
        info.assert_called_once()

    def test_size_dialog_validation_and_apply(self):
        self.app.show_settings()
        dialog = self.app.settings_dialog
        panel = dialog.winfo_children()[0]
        entries = [item for item in panel.winfo_children() if isinstance(item, ttk.Entry)]
        buttons = [item for item in panel.winfo_children() if isinstance(item, ttk.Frame)][0].winfo_children()
        apply = next(item for item in buttons if item.cget('text') == 'Применить')
        entries[0].delete(0, 'end')
        entries[0].insert(0, '10')
        with patch('app.messagebox.showerror') as error:
            apply.invoke()
        error.assert_called_once()
        self.assertTrue(dialog.winfo_exists())
        for entry, value in zip(entries, ('1000', '700')):
            entry.delete(0, 'end')
            entry.insert(0, value)
        apply.invoke()
        self.app.update()
        self.assertEqual((self.app.winfo_width(), self.app.winfo_height()), (1000, 700))
        self.app.geometry('860x700')
        self.app.notebook.select(2)
        self.app.update()
        page = self.app.nametowidget(self.app.notebook.select())
        inputs = next(child for child in page.winfo_children() if child.grid_info().get('column') == 0)
        for child in inputs.winfo_children():
            if isinstance(child, ttk.Button):
                self.assertLessEqual(child.winfo_rooty() + child.winfo_height(),
                                     page.winfo_rooty() + page.winfo_height())

    def test_help_and_about(self):
        with patch('app.messagebox.showinfo') as info:
            self.app.show_help()
            self.app.show_about()
        self.assertEqual(info.call_count, 2)


if __name__ == '__main__':
    unittest.main()
