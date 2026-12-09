"""SQLite database layer: schema, connection handling and first-run setup."""
import os
import re
import secrets
import sqlite3
import unicodedata

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    slug        TEXT    NOT NULL UNIQUE,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    image       TEXT    NOT NULL DEFAULT '',
    is_active   INTEGER NOT NULL DEFAULT 1,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);

CREATE TABLE IF NOT EXISTS admins (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "restaurant_name": "Ember Burger House",
    "tagline": "2014-yildan beri olovda pishirilgan burgerlar, qoʻlda toʻgʻralgan fri va uy souslari.",
    "address": "Grill koʻchasi 24, shahar markazi",
    "phone": "+998 90 123 45 67",
    "hours": "Du–Ya · 11:00 – 23:00",
    "currency_symbol": "$",
    "currency_position": "before",
}


def get_db():
    """Return a per-request SQLite connection."""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "category"


def unique_slug(conn, name, exclude_id=None):
    base = slugify(name)
    slug, n = base, 2
    while True:
        row = conn.execute("SELECT id FROM categories WHERE slug = ?", (slug,)).fetchone()
        if row is None or row["id"] == exclude_id:
            return slug
        slug = f"{base}-{n}"
        n += 1


def init_db(app):
    """Create tables, default settings, the first admin and (optionally) the starter menu."""
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA)

    for key, value in DEFAULT_SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value))

    if conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0] == 0:
        _create_first_admin(app, conn)

    fresh = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0
    if fresh and app.config.get("SEED_STARTER_MENU", True):
        from seed_data import STARTER_MENU

        for c_order, (cat_name, items) in enumerate(STARTER_MENU, start=1):
            cur = conn.execute(
                "INSERT INTO categories (name, slug, sort_order) VALUES (?, ?, ?)",
                (cat_name, unique_slug(conn, cat_name), c_order),
            )
            for p_order, (name, desc, price, image) in enumerate(items, start=1):
                conn.execute(
                    "INSERT INTO products (category_id, name, description, price_cents, image, sort_order)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (cur.lastrowid, name, desc, round(price * 100), image, p_order),
                )
    _translate_legacy_english(conn)
    _apply_admin_password_env(conn)
    conn.commit()
    conn.close()


def _translate_legacy_english(conn):
    """Oldingi inglizcha boshlangʻich menyuni oʻzbekchaga oʻtkazadi.

    Faqat admin hali oʻzgartirmagan (matni aynan eski inglizcha) yozuvlar almashtiriladi.
    """
    from seed_data import LEGACY_SETTINGS, MENU

    for cat_uz, cat_en, items in MENU:
        row = conn.execute("SELECT id FROM categories WHERE name = ? COLLATE BINARY", (cat_en,)).fetchone()
        clash = conn.execute("SELECT 1 FROM categories WHERE name = ?", (cat_uz,)).fetchone()
        if row and not clash:
            conn.execute("UPDATE categories SET name = ?, slug = ? WHERE id = ?",
                         (cat_uz, unique_slug(conn, cat_uz, exclude_id=row["id"]), row["id"]))
        for n_uz, d_uz, n_en, d_en, _price, _img in items:
            conn.execute("UPDATE products SET name = ?, description = ? WHERE name = ? AND description = ?",
                         (n_uz, d_uz, n_en, d_en))
    for key, (old, new) in LEGACY_SETTINGS.items():
        conn.execute("UPDATE settings SET value = ? WHERE key = ? AND value = ?", (new, key, old))
    conn.execute("UPDATE settings SET value = ? WHERE key = 'phone' AND value = ?",
                 ("+998 90 123 45 67", "+1 (555) 014-2290"))


def _apply_admin_password_env(conn):
    """ADMIN_PASSWORD oʻzgartirilgan boʻlsa, birinchi admin parolini shu qiymatga almashtiradi.

    Qoʻllangan qiymatning xeshi saqlanadi: oʻzgaruvchi oʻzgarmaguncha admin
    panelda qoʻyilgan parol saqlanib qoladi.
    """
    from werkzeug.security import check_password_hash

    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        return
    row = conn.execute("SELECT value FROM settings WHERE key = 'admin_password_env'").fetchone()
    if row and check_password_hash(row["value"], password):
        return  # bu qiymat allaqachon qoʻllangan
    admin = conn.execute("SELECT id FROM admins ORDER BY id LIMIT 1").fetchone()
    if admin is None:
        return
    conn.execute("UPDATE admins SET password_hash = ? WHERE id = ?",
                 (generate_password_hash(password), admin["id"]))
    conn.execute("INSERT INTO settings (key, value) VALUES ('admin_password_env', ?) "
                 "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (generate_password_hash(password),))


def _create_first_admin(app, conn):
    username = os.environ.get("ADMIN_USERNAME", "admin")
    password = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(10)
    conn.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        (username, generate_password_hash(password)),
    )
    if app.config.get("TESTING"):
        return
    path = app.config["CREDENTIALS_FILE"]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(
            "Ember Burger House - birinchi admin kirish maʼlumotlari\n"
            "======================================================\n"
            f"Admin sahifa : http://127.0.0.1:{app.config.get('PORT', 5000)}/admin\n"
            f"Login        : {username}\n"
            f"Parol        : {password}\n\n"
            "Parolni Admin > Sozlamalar boʻlimida oʻzgartiring. Parol\n"
            "oʻzgartirilishi bilan bu fayl avtomatik oʻchiriladi.\n"
        )
    print(f"\n  Birinchi admin yaratildi. Kirish maʼlumotlari: {path}\n")
