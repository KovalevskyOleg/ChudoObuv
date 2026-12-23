import os
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

from src.catalog_views import (
    CartFrame,
    CatalogFrame,
    LoginFrame,
    ProductDetailFrame,
)
from src.config import (
    APP_TITLE_PREFIX,
    DEFAULT_IMAGE_NAME,
    ICON_CANDIDATES,
    LOGO_CANDIDATES,
    RESOURCES_DIR,
)
from src.database import DatabaseManager
from src.order_views import (
    OrderCreateFrame,
    OrderDetailFrame,
    OrderEditFrame,
    OrdersListFrame,
)
from src.styles import (
    COLOR_ACCENT,
    COLOR_BG_MAIN,
    COLOR_BG_SECONDARY,
    COLOR_BUTTON_TEXT,
    COLOR_TEXT,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_TITLE,
)


class ChudoObuvApp(tk.Tk):
    """Главное окно приложения торговой компании «Чудо Обувь»."""

    def __init__(self):
        super().__init__()
        self.geometry("1020x680")
        self.minsize(900, 580)
        self.configure(bg=COLOR_BG_MAIN)

        self.db = DatabaseManager()
        self.current_user = None
        self.cart_items = []
        self.logo_candidates = LOGO_CANDIDATES
        self.image_cache = {}
        self.current_frame = None

        self.configure_styles()
        self.setup_window_icon()
        self.build_shell()
        self.show_login()

    def configure_styles(self):
        style = ttk.Style(self)
        style.configure("Treeview", font=FONT_BODY, rowheight=26)
        style.configure("Treeview.Heading", font=FONT_BODY_BOLD)

    def setup_window_icon(self):
        """Устанавливает иконку приложения из папки resources без искажений."""
        for name in ICON_CANDIDATES:
            path = os.path.join(RESOURCES_DIR, name)
            if not os.path.isfile(path):
                continue
            if name.lower().endswith(".ico"):
                try:
                    self.iconbitmap(path)
                    return
                except tk.TclError:
                    pass
            try:
                pil_img = Image.open(path)
                photo = ImageTk.PhotoImage(pil_img)
                self.iconphoto(True, photo)
                self.image_cache["__app_icon__"] = photo
                return
            except Exception:
                pass

    def build_shell(self):
        # Верхняя шапка приложения с логотипом и ФИО пользователя справа
        self.header = tk.Frame(self, bg=COLOR_BG_SECONDARY, padx=14, pady=8)

        logo_img = self.load_image_from_candidates(LOGO_CANDIDATES, (46, 46))
        if logo_img is not None:
            logo_label = tk.Label(self.header, image=logo_img, bg=COLOR_BG_SECONDARY)
            logo_label.image = logo_img
            logo_label.pack(side="left", padx=(0, 12))

        self.header_title = tk.Label(
            self.header,
            text="ООО «Чудо Обувь»",
            font=FONT_TITLE,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        )
        self.header_title.pack(side="left")

        right_box = tk.Frame(self.header, bg=COLOR_BG_SECONDARY)
        right_box.pack(side="right")

        self.user_label = tk.Label(
            right_box,
            text="",
            font=FONT_BODY_BOLD,
            bg=COLOR_BG_SECONDARY,
            fg=COLOR_TEXT
        )
        self.user_label.pack(side="left", padx=(0, 12))

        logout_btn = tk.Button(
            right_box,
            text="Выйти",
            font=FONT_BODY,
            bg=COLOR_BG_MAIN,
            fg=COLOR_TEXT,
            cursor="hand2",
            padx=10,
            command=self.logout
        )
        logout_btn.pack(side="left")

        self.content_area = tk.Frame(self, bg=COLOR_BG_MAIN)
        self.content_area.pack(fill="both", expand=True)

    def load_image_from_candidates(self, filenames, max_size):
        for name in filenames:
            path = os.path.join(RESOURCES_DIR, name)
            if os.path.isfile(path):
                return self.load_image_by_path(path, max_size)
        return None

    def load_product_image(self, image_name, max_size):
        """Загружает фото товара или картинку-заглушку picture.png с сохранением пропорций."""
        if image_name:
            candidate = os.path.join(RESOURCES_DIR, image_name)
            if os.path.isfile(candidate):
                photo = self.load_image_by_path(candidate, max_size)
                if photo is not None:
                    return photo

        fallback = os.path.join(RESOURCES_DIR, DEFAULT_IMAGE_NAME)
        if os.path.isfile(fallback):
            photo = self.load_image_by_path(fallback, max_size)
            if photo is not None:
                return photo

        empty = tk.PhotoImage(width=max_size[0], height=max_size[1])
        return empty

    def load_image_by_path(self, path, max_size):
        cache_key = (path, max_size)
        if cache_key in self.image_cache:
            return self.image_cache[cache_key]
        try:
            with Image.open(path) as img:
                copy_img = img.copy()
                # thumbnail сохраняет исходные пропорции логотипа и фото товара
                copy_img.thumbnail(max_size, Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(copy_img)
                self.image_cache[cache_key] = photo
                return photo
        except Exception:
            return None

    def set_user(self, user):
        self.current_user = user
        self.cart_items.clear()
        if user is not None:
            fio = self.get_user_fio()
            self.user_label.config(text=f"{fio} ({user['role_name']})")
        else:
            self.user_label.config(text="Гость")

    def get_user_fio(self):
        if self.current_user is None:
            return ""
        parts = [
            self.current_user["last_name"],
            self.current_user["first_name"],
            self.current_user.get("patronymic") or ""
        ]
        return " ".join(part for part in parts if part)

    def logout(self):
        self.set_user(None)
        self.show_login()

    def switch_frame(self, new_frame, title_suffix, show_header=True):
        if self.current_frame is not None:
            self.current_frame.destroy()

        if show_header:
            self.header.pack(side="top", fill="x", before=self.content_area)
        else:
            self.header.pack_forget()

        self.title(f"{APP_TITLE_PREFIX} — {title_suffix}")
        self.current_frame = new_frame
        self.current_frame.pack(fill="both", expand=True)

    def show_login(self):
        frame = LoginFrame(self.content_area, self)
        self.switch_frame(frame, "Авторизация", show_header=False)

    def show_catalog(self):
        frame = CatalogFrame(self.content_area, self)
        self.switch_frame(frame, "Каталог товаров", show_header=True)

    def show_product_detail(self, product_id):
        frame = ProductDetailFrame(self.content_area, self, product_id)
        self.switch_frame(frame, "Карточка товара", show_header=True)

    def show_cart(self):
        frame = CartFrame(self.content_area, self)
        self.switch_frame(frame, "Оформление заказа", show_header=True)

    def show_orders(self):
        frame = OrdersListFrame(self.content_area, self)
        self.switch_frame(frame, "Список заказов", show_header=True)

    def show_order_detail(self, order_id):
        frame = OrderDetailFrame(self.content_area, self, order_id)
        self.switch_frame(frame, f"Состав заказа № {order_id}", show_header=True)

    def show_order_create(self):
        frame = OrderCreateFrame(self.content_area, self)
        self.switch_frame(frame, "Добавление заказа", show_header=True)

    def show_order_edit(self, order_id):
        frame = OrderEditFrame(self.content_area, self, order_id)
        self.switch_frame(frame, f"Редактирование заказа № {order_id}", show_header=True)


if __name__ == "__main__":
    app = ChudoObuvApp()
    app.mainloop()