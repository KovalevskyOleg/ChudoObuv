import psycopg2
from psycopg2.extras import RealDictCursor

from src.config import DB_CONFIG
from src.discount import calculate_discounted_price, get_previous_month_bounds


class DatabaseManager:
    """Класс для работы с базой данных PostgreSQL магазина «Чудо Обувь»."""

    def get_connection(self):
        return psycopg2.connect(**DB_CONFIG)

    def authenticate_by_login(self, login):
        """Поиск пользователя по логину без пароля."""
        query = """
            SELECT u.user_id,
                   u.last_name,
                   u.first_name,
                   u.patronymic,
                   u.login,
                   r.role_name
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            WHERE u.login = %s
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (login.strip(),))
                return cur.fetchone()

    def get_categories(self):
        """Возвращает список всех категорий для выпадающего фильтра."""
        query = "SELECT category_name FROM categories ORDER BY category_name"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return [row[0] for row in rows]

    def get_clients(self):
        """Возвращает пользователей для выбора клиента при создании заказа."""
        query = """
            SELECT u.user_id,
                   TRIM(
                       u.last_name || ' ' || u.first_name ||
                       COALESCE(' ' || u.patronymic, '')
                   ) AS full_name,
                   r.role_name
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            ORDER BY u.last_name, u.first_name
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return cur.fetchall()

    def get_products_with_discounts(self):
        """Загружает каталог моделей, суммарные остатки и рассчитывает скидку 25%."""
        prev_start, prev_end = get_previous_month_bounds()

        # Определяем модели, которые заказывались в предыдущем календарном месяце
        ordered_query = """
            SELECT DISTINCT si.product_id
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN stock_items si ON si.stock_item_id = oi.stock_item_id
            WHERE o.order_date BETWEEN %s AND %s
        """

        products_query = """
            SELECT p.product_id,
                   p.product_name,
                   p.image_path,
                   p.description,
                   p.composition,
                   p.price,
                   c.category_name,
                   sc.subcategory_name,
                   m.manufacturer_name,
                   COALESCE(SUM(si.stock_qty), 0) AS total_qty
            FROM products p
            JOIN subcategories sc ON sc.subcategory_id = p.subcategory_id
            JOIN categories c ON c.category_id = sc.category_id
            JOIN manufacturers m ON m.manufacturer_id = p.manufacturer_id
            LEFT JOIN stock_items si ON si.product_id = p.product_id
            GROUP BY p.product_id, c.category_name, sc.subcategory_name, m.manufacturer_name
            ORDER BY p.product_id
        """

        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(ordered_query, (prev_start, prev_end))
                ordered_ids = {row[0] for row in cur.fetchall()}

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(products_query)
                products = cur.fetchall()

        for item in products:
            has_prev_orders = item["product_id"] in ordered_ids
            final_price, discount_pct = calculate_discounted_price(
                item["price"],
                has_prev_orders
            )
            item["final_price"] = final_price
            item["discount_percent"] = discount_pct

        return products

    def get_product_details(self, product_id):
        """Загружает актуальные данные модели и размерный ряд из БД."""
        all_products = self.get_products_with_discounts()
        product = next((p for p in all_products if p["product_id"] == product_id), None)
        if product is None:
            return None, []

        sizes_query = """
            SELECT si.stock_item_id,
                   s.size_value,
                   si.stock_qty
            FROM stock_items si
            JOIN sizes s ON s.size_id = si.size_id
            WHERE si.product_id = %s
            ORDER BY s.size_value
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sizes_query, (product_id,))
                sizes = cur.fetchall()

        return product, sizes

    def create_order(self, user_id, order_date, items):
        """Создаёт заказ, позиции заказа и атомарно списывает остатки со склада."""
        if not items:
            raise ValueError("Нельзя оформить пустой заказ.")

        conn = self.get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO orders (user_id, order_date) VALUES (%s, %s) RETURNING order_id",
                        (user_id, order_date)
                    )
                    order_id = cur.fetchone()[0]

                    for item in items:
                        # Проверяем и списываем остаток на уровне БД, чтобы не уйти в минус
                        cur.execute(
                            """
                            UPDATE stock_items
                            SET stock_qty = stock_qty - %s
                            WHERE stock_item_id = %s AND stock_qty >= %s
                            RETURNING stock_qty
                            """,
                            (item["quantity"], item["stock_item_id"], item["quantity"])
                        )
                        if cur.fetchone() is None:
                            raise ValueError(
                                f"Недостаточно остатка на складе для позиции «{item['product_name']}» "
                                f"(размер {item['size_value']})."
                            )

                        cur.execute(
                            """
                            INSERT INTO order_items (order_id, stock_item_id, quantity, unit_price)
                            VALUES (%s, %s, %s, %s)
                            """,
                            (order_id, item["stock_item_id"], item["quantity"], item["unit_price"])
                        )
            return order_id
        finally:
            conn.close()

    def get_orders(self):
        """Возвращает список всех заказов с датой, ФИО клиента и итоговой суммой."""
        query = """
            SELECT o.order_id,
                   o.order_date,
                   TRIM(
                       u.last_name || ' ' || u.first_name ||
                       COALESCE(' ' || u.patronymic, '')
                   ) AS client_fio,
                   COUNT(oi.order_item_id) AS items_count,
                   COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_amount
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            LEFT JOIN order_items oi ON oi.order_id = o.order_id
            GROUP BY o.order_id, o.order_date, u.last_name, u.first_name, u.patronymic
            ORDER BY o.order_id DESC
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return cur.fetchall()

    def get_order_details(self, order_id):
        """Возвращает шапку заказа и все его товарные позиции."""
        header_query = """
            SELECT o.order_id,
                   o.order_date,
                   TRIM(
                       u.last_name || ' ' || u.first_name ||
                       COALESCE(' ' || u.patronymic, '')
                   ) AS client_fio
            FROM orders o
            JOIN users u ON u.user_id = o.user_id
            WHERE o.order_id = %s
        """
        items_query = """
            SELECT oi.order_item_id,
                   oi.stock_item_id,
                   p.product_name,
                   m.manufacturer_name,
                   s.size_value,
                   oi.quantity,
                   oi.unit_price,
                   (oi.quantity * oi.unit_price) AS line_total
            FROM order_items oi
            JOIN stock_items si ON si.stock_item_id = oi.stock_item_id
            JOIN products p ON p.product_id = si.product_id
            JOIN manufacturers m ON m.manufacturer_id = p.manufacturer_id
            JOIN sizes s ON s.size_id = si.size_id
            WHERE oi.order_id = %s
            ORDER BY oi.order_item_id
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(header_query, (order_id,))
                header = cur.fetchone()
                cur.execute(items_query, (order_id,))
                items = cur.fetchall()
        return header, items

    def delete_order(self, order_id):
        """Удаляет заказ и возвращает его позиции обратно на склад."""
        conn = self.get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT stock_item_id, quantity FROM order_items WHERE order_id = %s",
                        (order_id,)
                    )
                    rows = cur.fetchall()
                    for stock_item_id, qty in rows:
                        cur.execute(
                            "UPDATE stock_items SET stock_qty = stock_qty + %s WHERE stock_item_id = %s",
                            (qty, stock_item_id)
                        )
                    cur.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
        finally:
            conn.close()

    def update_order_admin(self, order_id, new_order_date, removed_item_ids):
        """Обновляет дату заказа и удаляет выбранные позиции (с возвратом остатков)."""
        conn = self.get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE orders SET order_date = %s WHERE order_id = %s",
                        (new_order_date, order_id)
                    )
                    for item_id in removed_item_ids:
                        cur.execute(
                            """
                            DELETE FROM order_items
                            WHERE order_item_id = %s AND order_id = %s
                            RETURNING stock_item_id, quantity
                            """,
                            (item_id, order_id)
                        )
                        deleted = cur.fetchone()
                        if deleted is not None:
                            stock_item_id, qty = deleted
                            cur.execute(
                                "UPDATE stock_items SET stock_qty = stock_qty + %s WHERE stock_item_id = %s",
                                (qty, stock_item_id)
                            )
        finally:
            conn.close()