import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESOURCES_DIR = os.path.join(BASE_DIR, "resources")

# При режиме trust в PostgreSQL пароль можно оставить пустым
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "chudo_obuv_ex",
    "user": "postgres",
    "password": ""
}

APP_TITLE_PREFIX = "Чудо Обувь"
DEFAULT_IMAGE_NAME = "picture.png"
LOGO_CANDIDATES = ("logo.png", "icon.png", "picture.png")
ICON_CANDIDATES = ("icon.ico", "icon.png", "logo.png")