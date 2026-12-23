from datetime import date, datetime
from decimal import Decimal
import tkinter as tk
from tkinter import messagebox, ttk
import psycopg2

from src.styles import (
    COLOR_ACCENT,
    COLOR_BG_MAIN,
    COLOR_BG_SECONDARY,
    COLOR_BUTTON_TEXT,
    COLOR_LOW_STOCK,
    COLOR_TEXT,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SUBTITLE,
)


class OrdersListFrame(tk.Frame):
    """Экран списка заказов для Менеджера и Администратора."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.build_ui()
        self.load_orders()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 10))

        tk.Button(
            top_bar,
            text="← Назад к каталогу",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_catalog
        ).pack(side="left")

        tk.Label(
            top_bar,
            text="Управление заказами",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left", padx=16)

        columns = ("order_id", "order_date", "client", "items_count", "total")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=15)
        self.tree.heading("order_id", text="№ заказа")
        self.tree.heading("order_date", text="Дата заказа")
        self.tree.heading("client", text="ФИО клиента")
        self.tree.heading("items_count", text="Позиций")
        self.tree.heading("total", text="Итоговая сумма (₽)")

        self.tree.column("order_id", width=80, anchor="center")
        self.tree.column("order_date", width=110, anchor="center")
        self.tree.column("client", width=320)
        self.tree.column("items_count", width=90, anchor="center")
        self.tree.column("total", width=150, anchor="e")
        self.tree.pack(fill="both", expand=True, padx=12, pady=6)
        self.tree.bind("<Double-1>", lambda event: self.open_selected_order())

        btn_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=12, pady=10)
        btn_bar.pack(fill="x", padx=12, pady=(4, 12))

        tk.Button(
            btn_bar,
            text="Просмотр состава",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=12,
            command=self.open_selected_order
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            btn_bar,
            text="Добавить заказ",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=12,
            command=self.app.show_order_create
        ).pack(side="left", padx=(0, 8))

        # Редактирование заказа доступно только Администратору
        role = self.app.current_user["role_name"]
        if role == "Администратор":
            tk.Button(
                btn_bar,
                text="Редактировать заказ",
                font=FONT_BODY_BOLD,
                bg=COLOR_BG_MAIN,
                fg=COLOR_TEXT,
                cursor="hand2",
                padx=12,
                command=self.edit_selected_order
            ).pack(side="left", padx=(0, 8))

        tk.Button(
            btn_bar,
            text="Удалить заказ",
            font=FONT_BODY_BOLD,
            bg=COLOR_LOW_STOCK,
            fg=COLOR_TEXT,
            cursor="hand2",
            padx=12,
            command=self.delete_selected_order
        ).pack(side="right")

    def load_orders(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        try:
            orders = self.app.db.get_orders()
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось загрузить список заказов.\nДетали: {error}"
            )
            return

        for order in orders:
            self.tree.insert(
                "",
                "end",
                iid=str(order["order_id"]),
                values=(
                    order["order_id"],
                    str(order["order_date"]),
                    order["client_fio"],
                    order["items_count"],
                    f"{order['total_amount']:.2f}"
                )
            )

    def get_selected_order_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите заказ из списка.")
            return None
        return int(sel[0])

    def open_selected_order(self):
        order_id = self.get_selected_order_id()
        if order_id is not None:
            self.app.show_order_detail(order_id)

    def edit_selected_order(self):
        order_id = self.get_selected_order_id()
        if order_id is not None:
            self.app.show_order_edit(order_id)

    def delete_selected_order(self):
        order_id = self.get_selected_order_id()
        if order_id is None:
            return

        confirmed = messagebox.askyesno(
            "Подтверждение удаления",
            f"Вы уверены, что хотите удалить заказ № {order_id} вместе с его позициями?\n"
            "Отменить эту операцию будет невозможно."
        )
        if not confirmed:
            return

        try:
            self.app.db.delete_order(order_id)
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось удалить заказ № {order_id}.\nДетали: {error}"
            )
            return

        messagebox.showinfo("Информация", f"Заказ № {order_id} успешно удалён.")
        self.load_orders()


class OrderDetailFrame(tk.Frame):
    """Форма просмотра состава выбранного заказа."""

    def __init__(self, parent, app, order_id):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.order_id = order_id
        self.build_ui()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 10))

        tk.Button(
            top_bar,
            text="← Назад к заказам",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_orders
        ).pack(side="left")

        try:
            header, items = self.app.db.get_order_details(self.order_id)
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось загрузить состав заказа.\nДетали: {error}"
            )
            self.app.show_orders()
            return

        if header is None:
            messagebox.showerror("Ошибка", f"Заказ № {self.order_id} не найден.")
            self.app.show_orders()
            return

        info = tk.Frame(self, bg=COLOR_BG_MAIN, padx=14, pady=6)
        info.pack(fill="x")

        tk.Label(
            info,
            text=f"Заказ № {header['order_id']} от {header['order_date']} | Клиент: {header['client_fio']}",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        ).pack(anchor="w")

        columns = ("product", "manufacturer", "size", "qty", "price", "total")
        tree = ttk.Treeview(self, columns=columns, show="headings", height=14)
        tree.heading("product", text="Наименование модели")
        tree.heading("manufacturer", text="Производство")
        tree.heading("size", text="Размер")
        tree.heading("qty", text="Количество")
        tree.heading("price", text="Цена за ед. (₽)")
        tree.heading("total", text="Сумма (₽)")

        tree.column("product", width=310)
        tree.column("manufacturer", width=150)
        tree.column("size", width=70, anchor="center")
        tree.column("qty", width=80, anchor="center")
        tree.column("price", width=110, anchor="e")
        tree.column("total", width=110, anchor="e")
        tree.pack(fill="both", expand=True, padx=12, pady=8)

        total_sum = Decimal("0.00")
        for row in items:
            total_sum += Decimal(str(row["line_total"]))
            tree.insert(
                "",
                "end",
                values=(
                    row["product_name"],
                    row["manufacturer_name"],
                    row["size_value"],
                    row["quantity"],
                    f"{row['unit_price']:.2f}",
                    f"{row['line_total']:.2f}"
                )
            )

        tk.Label(
            self,
            text=f"Итоговая сумма по заказу: {total_sum:.2f} ₽",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        ).pack(anchor="e", padx=14, pady=(0, 14))


class OrderCreateFrame(tk.Frame):
    """Форма добавления нового заказа Менеджером или Администратором."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.clients = []
        self.products = []
        self.filtered_products = []
        self.selected_sizes = []
        self.draft_items = []
        self.build_ui()
        self.load_initial_data()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 8))

        tk.Button(
            top_bar,
            text="← Назад к заказам",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_orders
        ).pack(side="left")

        tk.Label(
            top_bar,
            text="Новый заказ: выбор клиента и товаров",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left", padx=16)

        # Выбор клиента и поиск модели по наименованию
        client_bar = tk.Frame(self, bg=COLOR_BG_MAIN, padx=14, pady=4)
        client_bar.pack(fill="x")

        tk.Label(
            client_bar,
            text="Клиент:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.client_var = tk.StringVar()
        self.client_combo = ttk.Combobox(
            client_bar,
            textvariable=self.client_var,
            state="readonly",
            font=FONT_BODY,
            width=36
        )
        self.client_combo.pack(side="left", padx=(8, 20))

        tk.Label(
            client_bar,
            text="Поиск товара:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.filter_products())
        tk.Entry(
            client_bar,
            textvariable=self.search_var,
            font=FONT_BODY,
            width=28
        ).pack(side="left", padx=8)

        # Таблица каталога для выбора товара
        prod_cols = ("name", "maker", "price", "qty")
        self.prod_tree = ttk.Treeview(
            self,
            columns=prod_cols,
            show="headings",
            height=6
        )
        self.prod_tree.heading("name", text="Наименование модели")
        self.prod_tree.heading("maker", text="Производство")
        self.prod_tree.heading("price", text="Цена со скидкой (₽)")
        self.prod_tree.heading("qty", text="Остаток")

        self.prod_tree.column("name", width=360)
        self.prod_tree.column("maker", width=160)
        self.prod_tree.column("price", width=140, anchor="e")
        self.prod_tree.column("qty", width=80, anchor="center")
        self.prod_tree.pack(fill="x", padx=12, pady=6)
        self.prod_tree.bind(
            "<<TreeviewSelect>>",
            lambda event: self.on_product_selected()
        )

        # Панель выбора размера и количества
        add_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=12, pady=8)
        add_bar.pack(fill="x", padx=12, pady=4)

        tk.Label(
            add_bar,
            text="Размер:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.size_var = tk.StringVar()
        self.size_combo = ttk.Combobox(
            add_bar,
            textvariable=self.size_var,
            state="readonly",
            font=FONT_BODY,
            width=26
        )
        self.size_combo.pack(side="left", padx=(6, 14))

        tk.Label(
            add_bar,
            text="Количество:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.qty_var = tk.StringVar(value="1")
        tk.Entry(
            add_bar,
            textvariable=self.qty_var,
            font=FONT_BODY,
            width=8
        ).pack(side="left", padx=(6, 14))

        tk.Button(
            add_bar,
            text="Добавить позицию",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            command=self.add_draft_item
        ).pack(side="left")

        # Список добавленных позиций будущего заказа
        draft_cols = ("name", "maker", "size", "qty", "price", "total")
        self.draft_tree = ttk.Treeview(
            self,
            columns=draft_cols,
            show="headings",
            height=6
        )
        self.draft_tree.heading("name", text="Модель")
        self.draft_tree.heading("maker", text="Производство")
        self.draft_tree.heading("size", text="Размер")
        self.draft_tree.heading("qty", text="Кол-во")
        self.draft_tree.heading("price", text="Цена (₽)")
        self.draft_tree.heading("total", text="Сумма (₽)")

        self.draft_tree.column("name", width=300)
        self.draft_tree.column("maker", width=140)
        self.draft_tree.column("size", width=70, anchor="center")
        self.draft_tree.column("qty", width=70, anchor="center")
        self.draft_tree.column("price", width=100, anchor="e")
        self.draft_tree.column("total", width=100, anchor="e")
        self.draft_tree.pack(fill="both", expand=True, padx=12, pady=6)

        bottom_bar = tk.Frame(self, bg=COLOR_BG_MAIN, padx=12, pady=8)
        bottom_bar.pack(fill="x")

        tk.Button(
            bottom_bar,
            text="Удалить позицию",
            font=FONT_BODY_BOLD,
            bg=COLOR_LOW_STOCK,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.remove_draft_item
        ).pack(side="left")

        self.total_label = tk.Label(
            bottom_bar,
            text="Итого: 0.00 ₽",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        )
        self.total_label.pack(side="left", padx=20)

        tk.Button(
            bottom_bar,
            text="Сохранить заказ",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=14,
            pady=4,
            command=self.save_new_order
        ).pack(side="right")

    def load_initial_data(self):
        try:
            self.clients = self.app.db.get_clients()
            self.products = self.app.db.get_products_with_discounts()
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось загрузить справочники для создания заказа.\nДетали: {error}"
            )
            self.app.show_orders()
            return

        client_names = [f"{c['full_name']} ({c['role_name']})" for c in self.clients]
        self.client_combo["values"] = client_names
        if client_names:
            self.client_var.set(client_names[0])

        self.filter_products()

    def filter_products(self):
        for row_id in self.prod_tree.get_children():
            self.prod_tree.delete(row_id)

        query = self.search_var.get().strip().lower()
        self.filtered_products = [
            p for p in self.products
            if not query or query in p["product_name"].lower()
        ]
        for prod in self.filtered_products:
            self.prod_tree.insert(
                "",
                "end",
                iid=str(prod["product_id"]),
                values=(
                    prod["product_name"],
                    prod["manufacturer_name"],
                    f"{prod['final_price']:.2f}",
                    prod["total_qty"]
                )
            )

    def on_product_selected(self):
        sel = self.prod_tree.selection()
        if not sel:
            return
        product_id = int(sel[0])
        try:
            _, sizes = self.app.db.get_product_details(product_id)
        except psycopg2.Error as error:
            messagebox.showerror("Ошибка базы данных", f"Ошибка загрузки размеров: {error}")
            return

        self.selected_sizes = [s for s in sizes if int(s["stock_qty"]) > 0]
        labels = [
            f"{s['size_value']} (остаток {s['stock_qty']})"
            for s in self.selected_sizes
        ]
        self.size_combo["values"] = labels
        if labels:
            self.size_var.set(labels[0])
        else:
            self.size_var.set("")

    def add_draft_item(self):
        sel = self.prod_tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Сначала выберите модель обуви из списка.")
            return

        size_idx = self.size_combo.current()
        if size_idx < 0 or not self.selected_sizes:
            messagebox.showwarning("Предупреждение", "У выбранной модели нет доступных размеров.")
            return

        try:
            qty = int(self.qty_var.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Количество должно быть целым положительным числом.")
            return

        if qty <= 0:
            messagebox.showerror("Ошибка ввода", "Количество должно быть больше нуля.")
            return

        product_id = int(sel[0])
        product = next(p for p in self.products if p["product_id"] == product_id)
        size_row = self.selected_sizes[size_idx]
        stock_item_id = size_row["stock_item_id"]
        stock_qty = int(size_row["stock_qty"])

        existing = next(
            (d for d in self.draft_items if d["stock_item_id"] == stock_item_id),
            None
        )
        already = existing["quantity"] if existing is not None else 0
        if qty + already > stock_qty:
            messagebox.showwarning(
                "Предупреждение",
                f"Недостаточно товара на складе (доступно {stock_qty}, уже добавлено {already})."
            )
            return

        if existing is not None:
            existing["quantity"] += qty
        else:
            self.draft_items.append({
                "stock_item_id": stock_item_id,
                "product_name": product["product_name"],
                "manufacturer_name": product["manufacturer_name"],
                "size_value": size_row["size_value"],
                "quantity": qty,
                "unit_price": product["final_price"]
            })

        self.refresh_draft_table()

    def remove_draft_item(self):
        sel = self.draft_tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите позицию для удаления.")
            return
        del self.draft_items[int(sel[0])]
        self.refresh_draft_table()

    def refresh_draft_table(self):
        for row_id in self.draft_tree.get_children():
            self.draft_tree.delete(row_id)

        total_sum = Decimal("0.00")
        for idx, item in enumerate(self.draft_items):
            line_total = item["unit_price"] * item["quantity"]
            total_sum += line_total
            self.draft_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    item["product_name"],
                    item["manufacturer_name"],
                    item["size_value"],
                    item["quantity"],
                    f"{item['unit_price']:.2f}",
                    f"{line_total:.2f}"
                )
            )
        self.total_label.config(text=f"Итого: {total_sum:.2f} ₽")

    def save_new_order(self):
        client_idx = self.client_combo.current()
        if client_idx < 0:
            messagebox.showwarning("Предупреждение", "Выберите клиента.")
            return
        if not self.draft_items:
            messagebox.showwarning("Предупреждение", "Добавьте хотя бы одну товарную позицию.")
            return

        client_id = self.clients[client_idx]["user_id"]
        try:
            order_id = self.app.db.create_order(client_id, date.today(), self.draft_items)
        except ValueError as error:
            messagebox.showwarning("Предупреждение", str(error))
            return
        except psycopg2.Error as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось создать заказ.\nДетали: {error}")
            return

        messagebox.showinfo("Информация", f"Заказ № {order_id} успешно создан.")
        self.app.show_orders()


class OrderEditFrame(tk.Frame):
    """Форма редактирования заказа для Администратора (дата заказа и удаление позиций)."""

    def __init__(self, parent, app, order_id):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.order_id = order_id
        self.items = []
        self.removed_item_ids = []
        self.build_ui()
        self.load_order()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 10))

        tk.Button(
            top_bar,
            text="← Назад к заказам",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_orders
        ).pack(side="left")

        tk.Label(
            top_bar,
            text=f"Редактирование заказа № {self.order_id} (Администратор)",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left", padx=16)

        form_bar = tk.Frame(self, bg=COLOR_BG_MAIN, padx=14, pady=6)
        form_bar.pack(fill="x")

        self.client_label = tk.Label(
            form_bar,
            text="Клиент: ...",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        )
        self.client_label.pack(side="left", padx=(0, 20))

        tk.Label(
            form_bar,
            text="Дата заказа (ГГГГ-ММ-ДД):",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.date_var = tk.StringVar()
        tk.Entry(
            form_bar,
            textvariable=self.date_var,
            font=FONT_BODY,
            width=14
        ).pack(side="left", padx=8)

        columns = ("product", "maker", "size", "qty", "price", "total")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=12)
        self.tree.heading("product", text="Модель")
        self.tree.heading("maker", text="Производство")
        self.tree.heading("size", text="Размер")
        self.tree.heading("qty", text="Кол-во")
        self.tree.heading("price", text="Цена (₽)")
        self.tree.heading("total", text="Сумма (₽)")

        self.tree.column("product", width=300)
        self.tree.column("maker", width=150)
        self.tree.column("size", width=70, anchor="center")
        self.tree.column("qty", width=70, anchor="center")
        self.tree.column("price", width=100, anchor="e")
        self.tree.column("total", width=110, anchor="e")
        self.tree.pack(fill="both", expand=True, padx=12, pady=8)

        bottom_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=12, pady=10)
        bottom_bar.pack(fill="x", padx=12, pady=(0, 12))

        tk.Button(
            bottom_bar,
            text="Удалить выбранную позицию",
            font=FONT_BODY_BOLD,
            bg=COLOR_LOW_STOCK,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.mark_item_removed
        ).pack(side="left")

        tk.Button(
            bottom_bar,
            text="Сохранить изменения",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=14,
            command=self.save_changes
        ).pack(side="right")

    def load_order(self):
        try:
            header, items = self.app.db.get_order_details(self.order_id)
        except psycopg2.Error as error:
            messagebox.showerror("Ошибка базы данных", f"Не удалось загрузить заказ: {error}")
            self.app.show_orders()
            return

        if header is None:
            messagebox.showerror("Ошибка", f"Заказ № {self.order_id} не найден.")
            self.app.show_orders()
            return

        self.client_label.config(text=f"Клиент: {header['client_fio']}")
        self.date_var.set(str(header["order_date"]))
        self.items = list(items)
        self.refresh_table()

    def refresh_table(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for item in self.items:
            self.tree.insert(
                "",
                "end",
                iid=str(item["order_item_id"]),
                values=(
                    item["product_name"],
                    item["manufacturer_name"],
                    item["size_value"],
                    item["quantity"],
                    f"{item['unit_price']:.2f}",
                    f"{item['line_total']:.2f}"
                )
            )

    def mark_item_removed(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите позицию для удаления.")
            return

        if len(self.items) <= 1:
            messagebox.showwarning(
                "Предупреждение",
                "В заказе должна остаться хотя бы одна позиция.\n"
                "Чтобы удалить заказ полностью, используйте кнопку «Удалить заказ» в списке заказов."
            )
            return

        item_id = int(sel[0])
        self.removed_item_ids.append(item_id)
        self.items = [it for it in self.items if it["order_item_id"] != item_id]
        self.refresh_table()

    def save_changes(self):
        raw_date = self.date_var.get().strip()
        try:
            parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror(
                "Ошибка ввода",
                "Некорректный формат даты. Укажите дату в виде ГГГГ-ММ-ДД (например, 2026-04-28)."
            )
            return

        try:
            self.app.db.update_order_admin(
                self.order_id,
                parsed_date,
                self.removed_item_ids
            )
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось сохранить изменения заказа.\nДетали: {error}"
            )
            return

        messagebox.showinfo("Информация", f"Изменения заказа № {self.order_id} сохранены.")
        self.app.show_orders()