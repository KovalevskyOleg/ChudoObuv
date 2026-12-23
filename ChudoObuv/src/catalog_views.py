import os
from datetime import date
from decimal import Decimal
import tkinter as tk
from tkinter import messagebox, ttk
import psycopg2

from src.styles import (
    COLOR_ACCENT,
    COLOR_BG_MAIN,
    COLOR_BG_SECONDARY,
    COLOR_BORDER,
    COLOR_BUTTON_TEXT,
    COLOR_LOW_STOCK,
    COLOR_TEXT,
    COLOR_TEXT_MUTED,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_SMALL,
    FONT_SUBTITLE,
    FONT_TITLE,
)


class LoginFrame(tk.Frame):
    """Экран авторизации по логину без пароля или входа как гость."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.build_ui()

    def build_ui(self):
        center_box = tk.Frame(
            self,
            bg=COLOR_BG_SECONDARY,
            bd=1,
            relief="solid",
            padx=36,
            pady=30
        )
        center_box.place(relx=0.5, rely=0.5, anchor="center")

        logo_img = self.app.load_image_from_candidates(
            self.app.logo_candidates,
            (96, 96)
        )
        if logo_img is not None:
            logo_label = tk.Label(center_box, image=logo_img, bg=COLOR_BG_SECONDARY)
            logo_label.image = logo_img
            logo_label.pack(pady=(0, 10))

        title_label = tk.Label(
            center_box,
            text="«Чудо Обувь» — Вход в систему",
            font=FONT_TITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        )
        title_label.pack(pady=(0, 16))

        hint_label = tk.Label(
            center_box,
            text="Введите логин (пароль не требуется):",
            font=FONT_BODY,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        )
        hint_label.pack(anchor="w")

        self.login_var = tk.StringVar()
        login_entry = tk.Entry(
            center_box,
            textvariable=self.login_var,
            font=FONT_BODY,
            width=32
        )
        login_entry.pack(pady=(6, 14), ipady=4)
        login_entry.focus_set()
        login_entry.bind("<Return>", lambda event: self.handle_login())

        login_btn = tk.Button(
            center_box,
            text="Войти",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            activebackground=COLOR_ACCENT,
            cursor="hand2",
            width=26,
            pady=6,
            command=self.handle_login
        )
        login_btn.pack(pady=(0, 8))

        guest_btn = tk.Button(
            center_box,
            text="Просмотр каталога без входа (Гость)",
            font=FONT_BODY,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            width=30,
            pady=5,
            command=self.handle_guest
        )
        guest_btn.pack()

    def handle_login(self):
        login_text = self.login_var.get().strip()
        if not login_text:
            messagebox.showwarning(
                "Предупреждение",
                "Поле логина не заполнено. Введите логин пользователя или войдите как гость."
            )
            return

        try:
            user = self.app.db.authenticate_by_login(login_text)
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось проверить логин в базе данных.\nДетали: {error}"
            )
            return

        if user is None:
            messagebox.showerror(
                "Ошибка авторизации",
                f"Пользователь с логином «{login_text}» не найден.\n"
                "Проверьте правильность ввода логина (например, isivanov, papetrov, asidorova)."
            )
            return

        self.app.set_user(user)
        messagebox.showinfo(
            "Информация",
            f"Добро пожаловать, {self.app.get_user_fio()}!\nВаша роль: {user['role_name']}."
        )
        self.app.show_catalog()

    def handle_guest(self):
        self.app.set_user(None)
        self.app.show_catalog()


class CatalogFrame(tk.Frame):
    """Главный экран каталога моделей обуви с фильтрацией, сортировкой и поиском."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.all_products = []
        self.build_ui()
        self.load_data()

    def build_ui(self):
        is_authorized = self.app.current_user is not None

        # Панель управления (поиск, фильтр, сортировка, корзина, заказы)
        controls = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=10)
        controls.pack(fill="x", padx=12, pady=(8, 6))

        if is_authorized:
            tk.Label(
                controls,
                text="Поиск:",
                font=FONT_BODY_BOLD,
                bg=COLOR_BG_SECONDARY,
                fg=COLOR_TEXT
            ).pack(side="left")

            self.search_var = tk.StringVar()
            self.search_var.trace_add("write", lambda *args: self.render_cards())
            search_entry = tk.Entry(
                controls,
                textvariable=self.search_var,
                font=FONT_BODY,
                width=24
            )
            search_entry.pack(side="left", padx=(6, 14), ipady=2)

            tk.Label(
                controls,
                text="Категория:",
                font=FONT_BODY_BOLD,
                bg=COLOR_BG_SECONDARY,
                fg=COLOR_TEXT
            ).pack(side="left")

            self.category_var = tk.StringVar(value="Все категории")
            self.category_combo = ttk.Combobox(
                controls,
                textvariable=self.category_var,
                state="readonly",
                font=FONT_BODY,
                width=18
            )
            self.category_combo.pack(side="left", padx=(6, 14))
            self.category_combo.bind(
                "<<ComboboxSelected>>",
                lambda event: self.render_cards()
            )

            tk.Label(
                controls,
                text="Сортировка:",
                font=FONT_BODY_BOLD,
                bg=COLOR_BG_SECONDARY,
                fg=COLOR_TEXT
            ).pack(side="left")

            self.sort_var = tk.StringVar(value="Без сортировки")
            self.sort_combo = ttk.Combobox(
                controls,
                textvariable=self.sort_var,
                values=("Без сортировки", "Цена: по возрастанию", "Цена: по убыванию"),
                state="readonly",
                font=FONT_BODY,
                width=21
            )
            self.sort_combo.pack(side="left", padx=(6, 14))
            self.sort_combo.bind(
                "<<ComboboxSelected>>",
                lambda event: self.render_cards()
            )

            cart_count = len(self.app.cart_items)
            self.cart_btn = tk.Button(
                controls,
                text=f"Текущий заказ ({cart_count})",
                font=FONT_BODY_BOLD,
                bg=COLOR_ACCENT,
                fg=COLOR_BUTTON_TEXT,
                cursor="hand2",
                padx=10,
                command=self.open_cart
            )
            self.cart_btn.pack(side="right", padx=(6, 0))

            role = self.app.current_user["role_name"]
            if role in ("Менеджер", "Администратор"):
                orders_btn = tk.Button(
                    controls,
                    text="Заказы",
                    font=FONT_BODY_BOLD,
                    bg=COLOR_ACCENT,
                    fg=COLOR_BUTTON_TEXT,
                    cursor="hand2",
                    padx=12,
                    command=self.app.show_orders
                )
                orders_btn.pack(side="right", padx=(6, 0))
        else:
            tk.Label(
                controls,
                text="Режим гостя: просмотр каталога. Для поиска и заказа выполните вход по логину.",
                font=FONT_BODY,
                bg=COLOR_BG_SECONDARY,
                fg=COLOR_TEXT
            ).pack(side="left")

        # Прокручиваемая область карточек каталога
        list_wrapper = tk.Frame(self, bg=COLOR_BG_MAIN)
        list_wrapper.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.canvas = tk.Canvas(list_wrapper, bg=COLOR_BG_MAIN, highlightthickness=0)
        scrollbar = ttk.Scrollbar(
            list_wrapper,
            orient="vertical",
            command=self.canvas.yview
        )
        self.cards_container = tk.Frame(self.canvas, bg=COLOR_BG_MAIN)

        self.cards_container.bind(
            "<Configure>",
            lambda event: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0),
            window=self.cards_container,
            anchor="nw"
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(
                self.canvas_window,
                width=event.width
            )
        )
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Привязка колёсика мыши только пока открыт этот экран
        self.canvas.bind_all("<MouseWheel>", self.on_mouse_wheel)

    def destroy(self):
        self.canvas.unbind_all("<MouseWheel>")
        super().destroy()

    def on_mouse_wheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def load_data(self):
        try:
            self.all_products = self.app.db.get_products_with_discounts()
            if self.app.current_user is not None:
                categories = self.app.db.get_categories()
                self.category_combo["values"] = ["Все категории"] + categories
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось загрузить каталог товаров.\nДетали: {error}"
            )
            self.all_products = []
        self.render_cards()

    def render_cards(self):
        for widget in self.cards_container.winfo_children():
            widget.destroy()

        filtered = list(self.all_products)

        if self.app.current_user is not None:
            search_text = self.search_var.get().strip().lower()
            selected_category = self.category_var.get()
            sort_mode = self.sort_var.get()

            if selected_category and selected_category != "Все категории":
                filtered = [
                    p for p in filtered
                    if p["category_name"] == selected_category
                ]

            if search_text:
                filtered = [
                    p for p in filtered
                    if search_text in p["product_name"].lower()
                    or search_text in (p["description"] or "").lower()
                ]

            if sort_mode == "Цена: по возрастанию":
                filtered.sort(key=lambda p: p["final_price"])
            elif sort_mode == "Цена: по убыванию":
                filtered.sort(key=lambda p: p["final_price"], reverse=True)

        if not filtered:
            empty_label = tk.Label(
                self.cards_container,
                text="По заданным условиям модели обуви не найдены.",
                font=FONT_SUBTITLE,
                bg=COLOR_BG_MAIN,
                fg=COLOR_TEXT_MUTED,
                pady=30
            )
            empty_label.pack()
            return

        for product in filtered:
            self.create_product_card(product)

    def create_product_card(self, product):
        total_qty = int(product["total_qty"])
        # Подсветка #FF8080, если суммарное количество пар <= 3
        card_bg = COLOR_LOW_STOCK if total_qty <= 3 else COLOR_BG_MAIN

        card = tk.Frame(
            self.cards_container,
            bg=card_bg,
            bd=1,
            relief="solid",
            padx=12,
            pady=10,
            cursor="hand2" if self.app.current_user is not None else "arrow"
        )
        card.pack(fill="x", pady=5, padx=4)

        img_photo = self.app.load_product_image(product["image_path"], (110, 85))
        img_label = tk.Label(card, image=img_photo, bg=card_bg)
        img_label.image = img_photo
        img_label.pack(side="left", padx=(0, 14))

        info_frame = tk.Frame(card, bg=card_bg)
        info_frame.pack(side="left", fill="both", expand=True)

        header_text = f"{product['manufacturer_name']} | {product['product_name']}"
        lbl_title = tk.Label(
            info_frame,
            text=header_text,
            font=FONT_BODY_BOLD,
            bg=card_bg,
            fg=COLOR_TEXT,
            anchor="w"
        )
        lbl_title.pack(fill="x")

        lbl_cat = tk.Label(
            info_frame,
            text=f"Категория: {product['category_name']}",
            font=FONT_BODY,
            bg=card_bg,
            fg=COLOR_TEXT,
            anchor="w"
        )
        lbl_cat.pack(fill="x")

        lbl_qty = tk.Label(
            info_frame,
            text=f"Количество: {total_qty} пар",
            font=FONT_BODY,
            bg=card_bg,
            fg=COLOR_TEXT,
            anchor="w"
        )
        lbl_qty.pack(fill="x")

        comp_text = product["composition"] or "Не указан"
        lbl_comp = tk.Label(
            info_frame,
            text=f"Состав: {comp_text}",
            font=FONT_SMALL,
            bg=card_bg,
            fg=COLOR_TEXT_MUTED,
            anchor="w",
            wraplength=560,
            justify="left"
        )
        lbl_comp.pack(fill="x")

        price_frame = tk.Frame(card, bg=card_bg, padx=10)
        price_frame.pack(side="right", fill="y")

        final_price = product["final_price"]
        base_price = Decimal(str(product["price"]))
        if product["discount_percent"] > 0:
            lbl_price = tk.Label(
                price_frame,
                text=f"{final_price:.2f} ₽",
                font=FONT_SUBTITLE,
                bg=card_bg,
                fg=COLOR_TEXT
            )
            lbl_price.pack(anchor="e")

            lbl_old = tk.Label(
                price_frame,
                text=f"Без скидки: {base_price:.2f} ₽ (-{product['discount_percent']}%)",
                font=FONT_SMALL,
                bg=card_bg,
                fg=COLOR_TEXT_MUTED
            )
            lbl_old.pack(anchor="e")
        else:
            lbl_price = tk.Label(
                price_frame,
                text=f"{final_price:.2f} ₽",
                font=FONT_SUBTITLE,
                bg=card_bg,
                fg=COLOR_TEXT
            )
            lbl_price.pack(anchor="e")

        if self.app.current_user is not None:
            pid = product["product_id"]
            self.bind_click_recursive(card, lambda event, prod_id=pid: self.open_product(prod_id))

    def bind_click_recursive(self, widget, callback):
        widget.bind("<Button-1>", callback)
        for child in widget.winfo_children():
            self.bind_click_recursive(child, callback)

    def open_product(self, product_id):
        self.app.show_product_detail(product_id)

    def open_cart(self):
        if not self.app.cart_items:
            messagebox.showinfo(
                "Информация",
                "В текущем заказе пока нет позиций. Нажмите на модель обуви в каталоге, чтобы выбрать размер и добавить пару."
            )
            return
        self.app.show_cart()


class ProductDetailFrame(tk.Frame):
    """Форма просмотра выбранной модели обуви и добавления позиции в заказ."""

    def __init__(self, parent, app, product_id):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.product_id = product_id
        self.product = None
        self.sizes = []
        self.available_sizes = []
        self.build_ui()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 10))

        back_btn = tk.Button(
            top_bar,
            text="← Назад к каталогу",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_catalog
        )
        back_btn.pack(side="left")

        cart_btn = tk.Button(
            top_bar,
            text=f"Перейти к заказу ({len(self.app.cart_items)})",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            command=self.go_to_cart
        )
        cart_btn.pack(side="right")

        try:
            self.product, self.sizes = self.app.db.get_product_details(self.product_id)
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось загрузить данные о модели.\nДетали: {error}"
            )
            self.app.show_catalog()
            return

        if self.product is None:
            messagebox.showerror("Ошибка", "Выбранная модель не найдена в базе данных.")
            self.app.show_catalog()
            return

        content = tk.Frame(self, bg=COLOR_BG_MAIN, padx=20, pady=10)
        content.pack(fill="both", expand=True)

        left_col = tk.Frame(content, bg=COLOR_BG_MAIN)
        left_col.pack(side="left", anchor="n", padx=(0, 24))

        img_photo = self.app.load_product_image(self.product["image_path"], (240, 200))
        img_label = tk.Label(
            left_col,
            image=img_photo,
            bg=COLOR_BG_MAIN,
            bd=1,
            relief="solid"
        )
        img_label.image = img_photo
        img_label.pack()

        right_col = tk.Frame(content, bg=COLOR_BG_MAIN)
        right_col.pack(side="left", fill="both", expand=True)

        tk.Label(
            right_col,
            text=self.product["product_name"],
            font=FONT_TITLE,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            anchor="w",
            wraplength=560,
            justify="left"
        ).pack(fill="x", pady=(0, 6))

        price_str = f"{self.product['final_price']:.2f} ₽"
        if self.product["discount_percent"] > 0:
            price_str += f" (скидка {self.product['discount_percent']}%, обычная цена {self.product['price']:.2f} ₽)"

        details_lines = [
            f"Производство: {self.product['manufacturer_name']}",
            f"Категория: {self.product['category_name']} / {self.product['subcategory_name']}",
            f"Цена со скидкой: {price_str}",
            f"Состав: {self.product['composition'] or 'Не указан'}",
            f"Описание: {self.product['description'] or 'Не указано'}",
        ]
        for line in details_lines:
            tk.Label(
                right_col,
                text=line,
                font=FONT_BODY,
                bg=COLOR_BG_MAIN,
                fg=COLOR_TEXT,
                anchor="w",
                wraplength=560,
                justify="left"
            ).pack(fill="x", pady=2)

        size_row_text = ", ".join(
            f"{row['size_value']} ({row['stock_qty']} шт.)" for row in self.sizes
        )
        if not size_row_text:
            size_row_text = "Нет данных о размерах"

        tk.Label(
            right_col,
            text=f"Размерный ряд: {size_row_text}",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            anchor="w",
            wraplength=560,
            justify="left"
        ).pack(fill="x", pady=(8, 12))

        # Блок добавления в заказ
        order_box = tk.Frame(
            right_col,
            bg=COLOR_BG_SECONDARY,
            bd=1,
            relief="solid",
            padx=14,
            pady=12
        )
        order_box.pack(fill="x")

        self.available_sizes = [row for row in self.sizes if int(row["stock_qty"]) > 0]

        if not self.available_sizes:
            tk.Label(
                order_box,
                text="К сожалению, все размеры данной модели закончились на складе.",
                font=FONT_BODY_BOLD,
                bg=COLOR_BG_SECONDARY,
                fg=COLOR_TEXT
            ).pack(anchor="w")
            return

        tk.Label(
            order_box,
            text="Доступный размер:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))

        size_labels = [
            f"{row['size_value']} (доступно {row['stock_qty']} пар)"
            for row in self.available_sizes
        ]
        self.size_var = tk.StringVar(value=size_labels[0])
        self.size_combo = ttk.Combobox(
            order_box,
            textvariable=self.size_var,
            values=size_labels,
            state="readonly",
            font=FONT_BODY,
            width=26
        )
        self.size_combo.grid(row=0, column=1, padx=(0, 14))

        tk.Label(
            order_box,
            text="Количество:",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).grid(row=0, column=2, sticky="w", padx=(0, 8))

        self.qty_var = tk.StringVar(value="1")
        qty_entry = tk.Entry(
            order_box,
            textvariable=self.qty_var,
            font=FONT_BODY,
            width=8
        )
        qty_entry.grid(row=0, column=3, padx=(0, 14))

        add_btn = tk.Button(
            order_box,
            text="Добавить в заказ",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=12,
            command=self.add_to_cart
        )
        add_btn.grid(row=0, column=4)

    def add_to_cart(self):
        idx = self.size_combo.current()
        if idx < 0:
            messagebox.showwarning("Предупреждение", "Выберите размер обуви.")
            return

        selected_size = self.available_sizes[idx]
        raw_qty = self.qty_var.get().strip()

        try:
            qty = int(raw_qty)
        except ValueError:
            messagebox.showerror(
                "Ошибка ввода",
                "Количество должно быть целым положительным числом."
            )
            return

        if qty <= 0:
            messagebox.showerror(
                "Ошибка ввода",
                "Количество пар должно быть больше нуля."
            )
            return

        stock_qty = int(selected_size["stock_qty"])
        stock_item_id = selected_size["stock_item_id"]

        # Учитываем уже добавленное количество этой же позиции в текущем заказе
        existing = next(
            (item for item in self.app.cart_items if item["stock_item_id"] == stock_item_id),
            None
        )
        already_in_cart = existing["quantity"] if existing is not None else 0

        if qty + already_in_cart > stock_qty:
            messagebox.showwarning(
                "Предупреждение",
                f"Недостаточно товара на складе. Доступно всего {stock_qty} пар "
                f"(в заказе уже {already_in_cart})."
            )
            return

        if existing is not None:
            existing["quantity"] += qty
        else:
            self.app.cart_items.append({
                "stock_item_id": stock_item_id,
                "product_id": self.product["product_id"],
                "product_name": self.product["product_name"],
                "manufacturer_name": self.product["manufacturer_name"],
                "size_value": selected_size["size_value"],
                "quantity": qty,
                "unit_price": self.product["final_price"],
                "max_qty": stock_qty
            })

        messagebox.showinfo(
            "Информация",
            f"Добавлено: {self.product['product_name']}, размер {selected_size['size_value']}, "
            f"{qty} шт."
        )
        self.app.show_product_detail(self.product_id)

    def go_to_cart(self):
        if not self.app.cart_items:
            messagebox.showinfo(
                "Информация",
                "Текущий заказ пуст. Сначала добавьте товарную позицию."
            )
            return
        self.app.show_cart()


class CartFrame(tk.Frame):
    """Экран просмотра, редактирования и подтверждения сформированного заказа."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=COLOR_BG_MAIN)
        self.app = app
        self.build_ui()
        self.refresh_table()

    def build_ui(self):
        top_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)
        top_bar.pack(fill="x", padx=12, pady=(8, 10))

        back_btn = tk.Button(
            top_bar,
            text="← Назад к каталогу",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.app.show_catalog
        )
        back_btn.pack(side="left")

        tk.Label(
            top_bar,
            text="Оформление текущего заказа",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left", padx=16)

        columns = ("product", "manufacturer", "size", "qty", "price", "total")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=12)
        self.tree.heading("product", text="Модель обуви")
        self.tree.heading("manufacturer", text="Производитель")
        self.tree.heading("size", text="Размер")
        self.tree.heading("qty", text="Кол-во")
        self.tree.heading("price", text="Цена (₽)")
        self.tree.heading("total", text="Сумма (₽)")

        self.tree.column("product", width=300)
        self.tree.column("manufacturer", width=150)
        self.tree.column("size", width=70, anchor="center")
        self.tree.column("qty", width=70, anchor="center")
        self.tree.column("price", width=100, anchor="e")
        self.tree.column("total", width=110, anchor="e")
        self.tree.pack(fill="both", expand=True, padx=12, pady=6)

        edit_bar = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=12, pady=10)
        edit_bar.pack(fill="x", padx=12, pady=6)

        tk.Label(
            edit_bar,
            text="Новое кол-во для выбранной строки:",
            font=FONT_BODY,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        ).pack(side="left")

        self.new_qty_var = tk.StringVar()
        tk.Entry(
            edit_bar,
            textvariable=self.new_qty_var,
            font=FONT_BODY,
            width=8
        ).pack(side="left", padx=8)

        tk.Button(
            edit_bar,
            text="Изменить количество",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.update_selected_qty
        ).pack(side="left", padx=(0, 12))

        tk.Button(
            edit_bar,
            text="Удалить позицию",
            font=FONT_BODY_BOLD,
            bg=COLOR_LOW_STOCK,
            fg=COLOR_TEXT,
            cursor="hand2",
            command=self.remove_selected_item
        ).pack(side="left")

        self.total_label = tk.Label(
            edit_bar,
            text="Итого: 0.00 ₽",
            font=FONT_SUBTITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        )
        self.total_label.pack(side="right")

        action_bar = tk.Frame(self, bg=COLOR_BG_MAIN, padx=12, pady=10)
        action_bar.pack(fill="x")

        tk.Button(
            action_bar,
            text="Отказаться от заказа",
            font=FONT_BODY_BOLD,
            bg=COLOR_LOW_STOCK,
            fg=COLOR_TEXT,
            cursor="hand2",
            padx=12,
            pady=6,
            command=self.cancel_order
        ).pack(side="left")

        tk.Button(
            action_bar,
            text="Подтвердить заказ",
            font=FONT_BODY_BOLD,
            bg=COLOR_ACCENT,
            fg=COLOR_BUTTON_TEXT,
            cursor="hand2",
            padx=16,
            pady=6,
            command=self.confirm_order
        ).pack(side="right")

    def refresh_table(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        total_sum = Decimal("0.00")
        for idx, item in enumerate(self.app.cart_items):
            line_total = item["unit_price"] * item["quantity"]
            total_sum += line_total
            self.tree.insert(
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

    def update_selected_qty(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите строку заказа для изменения.")
            return

        idx = int(sel[0])
        item = self.app.cart_items[idx]

        try:
            qty = int(self.new_qty_var.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите целое положительное число.")
            return

        if qty <= 0:
            messagebox.showerror("Ошибка ввода", "Количество должно быть больше нуля.")
            return

        if qty > item["max_qty"]:
            messagebox.showwarning(
                "Предупреждение",
                f"Нельзя указать больше доступного остатка ({item['max_qty']} пар)."
            )
            return

        item["quantity"] = qty
        self.refresh_table()

    def remove_selected_item(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Предупреждение", "Выберите строку заказа для удаления.")
            return

        idx = int(sel[0])
        del self.app.cart_items[idx]
        if not self.app.cart_items:
            messagebox.showinfo("Информация", "Все позиции удалены. Возврат в каталог.")
            self.app.show_catalog()
            return
        self.refresh_table()

    def cancel_order(self):
        answer = messagebox.askyesno(
            "Подтверждение",
            "Вы действительно хотите отказаться от оформления заказа? Все добавленные позиции будут очищены."
        )
        if answer:
            self.app.cart_items.clear()
            self.app.show_catalog()

    def confirm_order(self):
        if not self.app.cart_items:
            messagebox.showwarning("Предупреждение", "Невозможно оформить пустой заказ.")
            return

        try:
            order_id = self.app.db.create_order(
                self.app.current_user["user_id"],
                date.today(),
                self.app.cart_items
            )
        except ValueError as error:
            messagebox.showwarning("Предупреждение", str(error))
            return
        except psycopg2.Error as error:
            messagebox.showerror(
                "Ошибка базы данных",
                f"Не удалось сохранить заказ в базе данных.\nДетали: {error}"
            )
            return

        self.app.cart_items.clear()
        messagebox.showinfo(
            "Информация",
            f"Заказ № {order_id} успешно оформлен! Остатки на складе пересчитаны."
        )
        self.app.show_catalog()