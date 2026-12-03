"""Окно запроса системных сведений."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from client import ReportError, fetch_report, gib, report_rows, save_report


PROPERTY_TABS = {
    "Система": ("Компьютер", "Операционная система", "Архитектура", "Время сбора (UTC)"),
    "Процессор": ("Процессор", "Логические процессоры", "Загрузка процессора"),
    "Память": ("Оперативная память", "Доступно памяти", "Загрузка памяти"),
}


class InventoryWindow(ttk.Frame):
    def __init__(self, root: tk.Tk):
        super().__init__(root, padding=14)
        self.report = None
        self.responses = queue.SimpleQueue()
        self.status = tk.StringVar(value="Запустите агент и введите его адрес и код.")
        self.properties = {}
        self.pack(fill="both", expand=True)
        self.columnconfigure(2, weight=1)
        self.rowconfigure(0, weight=1)

        connection = ttk.Frame(self)
        connection.grid(row=0, column=0, sticky="ns")
        connection.columnconfigure(0, weight=1)
        connection.rowconfigure(7, weight=1)
        ttk.Label(connection, text="Подключение", font="TkHeadingFont").grid(
            row=0, column=0, sticky="w", pady=(2, 14)
        )
        ttk.Label(connection, text="IPv4-адрес").grid(row=1, column=0, sticky="w")
        self.address = ttk.Entry(connection, width=22)
        self.address.grid(row=2, column=0, sticky="ew", pady=(3, 10))
        ttk.Label(connection, text="Код доступа").grid(row=3, column=0, sticky="w")
        self.code = ttk.Entry(connection, width=22, show="•")
        self.code.grid(row=4, column=0, sticky="ew", pady=(3, 10))
        self.fetch = ttk.Button(connection, text="Запросить", command=self.start_request)
        self.fetch.grid(row=5, column=0, sticky="ew")
        ttk.Label(connection, textvariable=self.status, wraplength=164).grid(
            row=6, column=0, sticky="nw", pady=(10, 0)
        )
        self.save = ttk.Button(connection, text="Сохранить JSON…", command=self.save_current)
        self.save.grid(row=8, column=0, sticky="ew")
        self.save.state(["disabled"])
        self.address.bind("<Return>", self.start_request)
        self.code.bind("<Return>", self.start_request)
        self.address.focus_set()

        ttk.Separator(self, orient="vertical").grid(row=0, column=1, sticky="ns", padx=14)
        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=0, column=2, sticky="nsew")
        for title, labels in PROPERTY_TABS.items():
            tab = ttk.Frame(self.tabs, padding=14)
            self.tabs.add(tab, text=title)
            tab.columnconfigure(1, weight=1)
            for row, label in enumerate(labels):
                value = self.properties[label] = tk.StringVar(value="—")
                ttk.Label(tab, text=label).grid(row=row, column=0, sticky="nw", pady=(0, 14))
                ttk.Label(tab, textvariable=value, wraplength=270).grid(
                    row=row, column=1, sticky="nw", padx=(18, 0), pady=(0, 14)
                )

        drives = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(drives, text="Диски")
        drives.columnconfigure(0, weight=1)
        drives.rowconfigure(0, weight=1)
        self.disks = ttk.Treeview(drives, show="headings", columns=("mount", "total", "free"))
        for column, title, width in (
            ("mount", "Точка подключения", 235),
            ("total", "Объём", 105),
            ("free", "Свободно", 115),
        ):
            self.disks.heading(column, text=title, anchor="w")
            self.disks.column(column, width=width, minwidth=85)
        self.disks.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(drives, orient="vertical", command=self.disks.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.disks.configure(yscrollcommand=scroll.set)

    def start_request(self, event=None):
        if self.fetch.instate(["disabled"]):
            return
        self.report = None
        for value in self.properties.values():
            value.set("—")
        for row in self.disks.get_children():
            self.disks.delete(row)
        self.status.set("Запрос к агенту…")
        self.fetch.state(["disabled"])
        self.save.state(["disabled"])
        request = threading.Thread(target=self.worker, args=(self.address.get(), self.code.get()), daemon=True)
        request.start()
        self.after(50, self.show_response)

    def worker(self, address: str, code: str):
        try:
            self.responses.put((fetch_report(address, code), None))
        except ReportError as exc:
            self.responses.put((None, str(exc)))

    def show_response(self):
        try:
            report, error = self.responses.get_nowait()
        except queue.Empty:
            self.after(50, self.show_response)
            return
        self.fetch.state(["!disabled"])
        if error:
            self.status.set(error)
            return
        self.report = report
        values = dict(report_rows(report))
        for label, variable in self.properties.items():
            variable.set(values[label])
        for disk in report["disks"]:
            self.disks.insert("", "end", values=(
                disk["mount"], gib(disk["total_bytes"]), gib(disk["free_bytes"]),
            ))
        self.status.set("Сведения получены.")
        self.save.state(["!disabled"])

    def save_current(self):
        if self.report is None:
            return
        selected = filedialog.asksaveasfilename(
            parent=self,
            title="Сохранить отчёт",
            initialfile="system-info.json",
            defaultextension=".json",
            filetypes=[("Файл JSON", "*.json")],
            confirmoverwrite=False,
        )
        if not selected:
            return
        path = Path(selected)
        try:
            save_report(self.report, path)
        except ReportError as exc:
            messagebox.showerror("Сохранение отчёта", str(exc), parent=self)
            return
        self.status.set(f"Отчёт сохранён: {path.name}")


def main():
    root = tk.Tk()
    root.title("Системные сведения")
    root.geometry("900x460")
    root.minsize(760, 380)
    InventoryWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
