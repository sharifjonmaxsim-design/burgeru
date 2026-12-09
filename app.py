"""Ember Burger House - public menu website + admin panel.

Run:  python app.py      (then open http://127.0.0.1:5000 and /admin)
"""
import mimetypes
import os
import secrets
import time
import uuid
from datetime import timedelta
from functools import wraps

from flask import (
    Flask, g, jsonify, redirect, render_template, request,
    send_from_directory, session, url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import check_password_hash, generate_password_hash

import database
from database import DEFAULT_SETTINGS, get_db, unique_slug

# Windows' MIME registry often lacks these; make sure images/SVGs get the right type.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/svg+xml", ".svg")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# DATA_DIR (e.g. a Railway volume mounted at /data) holds everything that must survive redeploys.
DATA_DIR = os.environ.get("DATA_DIR") or BASE_DIR
INSTANCE_DIR = os.path.join(DATA_DIR, "instance")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
ON_RAILWAY = bool(os.environ.get("RAILWAY_ENVIRONMENT"))

# Login throttling: max failed attempts per IP inside the window.
MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_SECONDS = 15 * 60

IMAGE_SIGNATURES = (
    (b"\xff\xd8\xff", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
)


# --------------------------------------------------------------------------- helpers

def _load_secret_key():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    path = os.path.join(INSTANCE_DIR, "secret_key")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(secrets.token_hex(32))
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()


def detect_image_type(head):
    for signature, ext in IMAGE_SIGNATURES:
        if head.startswith(signature):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def parse_price(raw):
    """'8.99', '8,99', '12' -> cents (int). Raises ValueError on bad input."""
    text = str(raw or "").strip().replace(" ", "").replace(",", ".")
    if not text:
        raise ValueError("Narxni kiriting.")
    try:
        value = float(text)
    except ValueError:
        raise ValueError("Narx raqam boʻlishi kerak, masalan 8.99") from None
    if value < 0 or value > 100_000_000:
        raise ValueError("Narx 0 dan 100 000 000 gacha boʻlishi kerak.")
    return int(round(value * 100))


def as_bool(raw):
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def get_settings():
    rows = get_db().execute("SELECT key, value FROM settings").fetchall()
    data = dict(DEFAULT_SETTINGS)
    data.update({r["key"]: r["value"] for r in rows if r["key"] in DEFAULT_SETTINGS})
    return data


def format_price(cents, settings):
    value = cents / 100
    number = f"{value:,.0f}" if cents % 100 == 0 else f"{value:,.2f}"
    number = number.replace(",", " ")  # 45 000 (bo'shliq bilan, uzilmaydigan)
    symbol = settings.get("currency_symbol", "$")
    if settings.get("currency_position") == "after":
        return f"{number} {symbol}".strip()
    return f"{symbol}{number}"


def image_url(image):
    if not image:
        return url_for("static", filename="img/placeholder.svg")
    if image.startswith(("http://", "https://")):
        return image
    return url_for("uploaded_file", filename=image)


def product_dict(row):
    return {
        "id": row["id"],
        "category_id": row["category_id"],
        "category_name": row["category_name"] if "category_name" in row.keys() else None,
        "name": row["name"],
        "description": row["description"],
        "price": row["price_cents"] / 100,
        "price_cents": row["price_cents"],
        "image": row["image"],
        "image_url": image_url(row["image"]),
        "has_image": bool(row["image"]),
        "is_active": bool(row["is_active"]),
        "sort_order": row["sort_order"],
        "updated_at": row["updated_at"],
    }


def api_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


# --------------------------------------------------------------------------- app factory

def create_app(test_config=None):
    app = Flask(__name__, instance_path=INSTANCE_DIR)
    app.config.update(
        SECRET_KEY=_load_secret_key() if not test_config else "test-key",
        DATABASE=os.path.join(INSTANCE_DIR, "menu.db"),
        UPLOAD_FOLDER=UPLOAD_DIR,
        CREDENTIALS_FILE=os.path.join(INSTANCE_DIR, "admin_credentials.txt"),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1" or ON_RAILWAY,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SEED_STARTER_MENU=os.environ.get("SEED_STARTER_MENU", "1") != "0",
        PORT=int(os.environ.get("PORT", 5000)),
    )
    if test_config:
        app.config.update(test_config)

    if ON_RAILWAY or os.environ.get("TRUST_PROXY") == "1":
        # Behind Railway's proxy: use the real client IP (login limits) and https scheme.
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    database.init_db(app)
    app.teardown_appcontext(database.close_db)
    app.login_failures = {}

    register_routes(app)
    return app


def register_routes(app):

    # ----------------------------------------------------------------- security plumbing

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "img-src 'self' data: blob: https://images.unsplash.com; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'",
        )
        if request.path.startswith(("/admin", "/api")) or request.path == "/":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    def csrf_ok(token):
        expected = session.get("csrf")
        return bool(expected and token and secrets.compare_digest(str(expected), str(token)))

    def current_admin():
        admin_id = session.get("admin_id")
        if not admin_id:
            return None
        return get_db().execute("SELECT id, username FROM admins WHERE id = ?", (admin_id,)).fetchone()

    def admin_api(view):
        """Require a logged-in admin; require a CSRF header on every state-changing call."""
        @wraps(view)
        def wrapper(*args, **kwargs):
            admin = current_admin()
            if admin is None:
                return api_error("Sessiya muddati tugadi. Iltimos, qayta kiring.", 401)
            if request.method not in ("GET", "HEAD") and not csrf_ok(request.headers.get("X-CSRF-Token")):
                return api_error("Xavfsizlik tekshiruvidan oʻtmadi. Sahifani yangilang.", 403)
            g.admin = admin
            return view(*args, **kwargs)
        return wrapper

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_e):
        return api_error("Rasm juda katta. 8 MB dan kichik fayl tanlang.", 413)

    @app.errorhandler(404)
    def not_found(_e):
        if request.path.startswith("/api/"):
            return api_error("Topilmadi.", 404)
        return render_template("404.html", settings=get_settings()), 404

    # ----------------------------------------------------------------- public menu

    @app.route("/")
    def menu():
        db = get_db()
        settings = get_settings()
        categories = db.execute("SELECT * FROM categories ORDER BY sort_order, name").fetchall()
        products = db.execute(
            "SELECT * FROM products WHERE is_active = 1 ORDER BY sort_order, name"
        ).fetchall()
        by_cat = {}
        for p in products:
            by_cat.setdefault(p["category_id"], []).append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "description": p["description"],
                    "price": format_price(p["price_cents"], settings),
                    "image_url": image_url(p["image"]),
                }
            )
        sections = [
            {"id": c["id"], "name": c["name"], "slug": c["slug"], "products": by_cat[c["id"]]}
            for c in categories
            if by_cat.get(c["id"])
        ]
        return render_template("menu.html", settings=settings, sections=sections,
                               year=time.strftime("%Y"))

    @app.route("/api/menu")
    def api_menu():
        """Read-only public JSON of the live menu (active products only)."""
        db = get_db()
        settings = get_settings()
        cats = db.execute("SELECT id, name, slug FROM categories ORDER BY sort_order, name").fetchall()
        rows = db.execute(
            "SELECT * FROM products WHERE is_active = 1 ORDER BY sort_order, name"
        ).fetchall()
        result = []
        for c in cats:
            items = [
                {"id": r["id"], "name": r["name"], "description": r["description"],
                 "price": format_price(r["price_cents"], settings), "image_url": image_url(r["image"])}
                for r in rows if r["category_id"] == c["id"]
            ]
            if items:
                result.append({"id": c["id"], "name": c["name"], "slug": c["slug"], "products": items})
        return jsonify({"restaurant": settings["restaurant_name"], "categories": result})

    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename, max_age=31536000)

    # ----------------------------------------------------------------- admin pages

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if current_admin() is not None:
            return redirect(url_for("admin_dashboard"))
        error = None
        username = ""
        if request.method == "POST":
            ip = request.remote_addr or "?"
            now = time.time()
            failures = [t for t in app.login_failures.get(ip, []) if now - t < LOGIN_WINDOW_SECONDS]
            app.login_failures[ip] = failures
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            if not csrf_ok(request.form.get("csrf_token")):
                error = "Kirish formasi eskirdi. Qayta urinib koʻring."
            elif len(failures) >= MAX_LOGIN_FAILURES:
                wait = int((LOGIN_WINDOW_SECONDS - (now - failures[0])) / 60) + 1
                error = f"Juda koʻp notoʻgʻri urinish. {wait} daqiqa kutib, qayta urinib koʻring."
            else:
                row = get_db().execute(
                    "SELECT id, password_hash FROM admins WHERE username = ?", (username,)
                ).fetchone()
                if row and check_password_hash(row["password_hash"], password):
                    app.login_failures.pop(ip, None)
                    session.clear()  # prevent session fixation
                    session.permanent = True
                    session["admin_id"] = row["id"]
                    session["csrf"] = secrets.token_urlsafe(32)
                    return redirect(url_for("admin_dashboard"))
                failures.append(now)
                error = "Login yoki parol notoʻgʻri."
        return render_template("admin/login.html", error=error, username=username,
                               settings=get_settings()), (401 if error else 200)

    @app.route("/admin/logout", methods=["POST"])
    def admin_logout():
        if csrf_ok(request.form.get("csrf_token")):
            session.clear()
        return redirect(url_for("admin_login"))

    @app.route("/admin")
    @app.route("/admin/")
    def admin_dashboard():
        admin = current_admin()
        if admin is None:
            return redirect(url_for("admin_login"))
        return render_template("admin/dashboard.html", admin=admin, settings=get_settings())

    # ----------------------------------------------------------------- admin API: categories

    def category_list():
        rows = get_db().execute(
            """SELECT c.id, c.name, c.slug, c.sort_order,
                      COUNT(p.id) AS product_count,
                      COALESCE(SUM(p.is_active), 0) AS active_count
                 FROM categories c LEFT JOIN products p ON p.category_id = c.id
                GROUP BY c.id ORDER BY c.sort_order, c.name"""
        ).fetchall()
        return [dict(r) for r in rows]

    def validate_category_name(raw):
        name = " ".join(str(raw or "").split())
        if not name:
            raise ValueError("Kategoriya nomini kiriting.")
        if len(name) > 50:
            raise ValueError("Kategoriya nomi 50 ta belgidan oshmasligi kerak.")
        return name

    @app.route("/api/admin/categories", methods=["GET"])
    @admin_api
    def api_categories():
        return jsonify({"ok": True, "categories": category_list()})

    @app.route("/api/admin/categories", methods=["POST"])
    @admin_api
    def api_category_create():
        db = get_db()
        try:
            name = validate_category_name((request.get_json(silent=True) or {}).get("name"))
        except ValueError as e:
            return api_error(str(e))
        if db.execute("SELECT 1 FROM categories WHERE name = ?", (name,)).fetchone():
            return api_error(f'"{name}" nomli kategoriya allaqachon bor.', 409)
        order = db.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories").fetchone()[0]
        cur = db.execute("INSERT INTO categories (name, slug, sort_order) VALUES (?, ?, ?)",
                         (name, unique_slug(db, name), order))
        db.commit()
        return jsonify({"ok": True, "id": cur.lastrowid, "categories": category_list()}), 201

    @app.route("/api/admin/categories/<int:cat_id>", methods=["PUT"])
    @admin_api
    def api_category_update(cat_id):
        db = get_db()
        if not db.execute("SELECT 1 FROM categories WHERE id = ?", (cat_id,)).fetchone():
            return api_error("Kategoriya topilmadi.", 404)
        try:
            name = validate_category_name((request.get_json(silent=True) or {}).get("name"))
        except ValueError as e:
            return api_error(str(e))
        clash = db.execute("SELECT id FROM categories WHERE name = ? AND id != ?", (name, cat_id)).fetchone()
        if clash:
            return api_error(f'"{name}" nomli kategoriya allaqachon bor.', 409)
        db.execute("UPDATE categories SET name = ?, slug = ? WHERE id = ?",
                   (name, unique_slug(db, name, exclude_id=cat_id), cat_id))
        db.commit()
        return jsonify({"ok": True, "categories": category_list()})

    @app.route("/api/admin/categories/reorder", methods=["POST"])
    @admin_api
    def api_category_reorder():
        ids = (request.get_json(silent=True) or {}).get("ids")
        db = get_db()
        existing = {r[0] for r in db.execute("SELECT id FROM categories")}
        if not isinstance(ids, list) or set(ids) != existing or len(ids) != len(existing):
            return api_error("Kategoriyalar roʻyxati eskirgan. Sahifani yangilang.", 409)
        for order, cid in enumerate(ids, start=1):
            db.execute("UPDATE categories SET sort_order = ? WHERE id = ?", (order, cid))
        db.commit()
        return jsonify({"ok": True, "categories": category_list()})

    @app.route("/api/admin/categories/<int:cat_id>", methods=["DELETE"])
    @admin_api
    def api_category_delete(cat_id):
        db = get_db()
        if not db.execute("SELECT 1 FROM categories WHERE id = ?", (cat_id,)).fetchone():
            return api_error("Kategoriya topilmadi.", 404)
        images = [r["image"] for r in db.execute(
            "SELECT image FROM products WHERE category_id = ?", (cat_id,))]
        if images and not as_bool(request.args.get("with_products")):
            return jsonify({"ok": False, "needs_confirm": True, "product_count": len(images),
                            "error": "Bu kategoriyada hali mahsulotlar bor."}), 409
        db.execute("DELETE FROM categories WHERE id = ?", (cat_id,))  # products cascade
        db.commit()
        for img in images:
            remove_local_image(img)
        return jsonify({"ok": True, "categories": category_list()})

    # ----------------------------------------------------------------- admin API: products

    def remove_local_image(image):
        if not image or image.startswith(("http://", "https://")):
            return
        path = os.path.join(app.config["UPLOAD_FOLDER"], os.path.basename(image))
        try:
            os.remove(path)
        except OSError:
            pass

    def save_uploaded_image(file_storage):
        """Validate the file by its real content and store it under a random name."""
        head = file_storage.stream.read(16)
        file_storage.stream.seek(0)
        ext = detect_image_type(head)
        if ext is None:
            raise ValueError("Iltimos, JPG, PNG, WEBP yoki GIF rasm yuklang.")
        filename = f"{uuid.uuid4().hex}.{ext}"
        file_storage.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        return filename

    def fetch_product(pid):
        return get_db().execute(
            """SELECT p.*, c.name AS category_name FROM products p
               JOIN categories c ON c.id = p.category_id WHERE p.id = ?""", (pid,)
        ).fetchone()

    def read_product_form():
        form = request.form
        name = " ".join(form.get("name", "").split())
        if not name:
            raise ValueError("Mahsulot nomini kiriting.")
        if len(name) > 80:
            raise ValueError("Mahsulot nomi 80 ta belgidan oshmasligi kerak.")
        description = form.get("description", "").strip()
        if len(description) > 400:
            raise ValueError("Tavsif 400 ta belgidan oshmasligi kerak.")
        price_cents = parse_price(form.get("price"))
        try:
            category_id = int(form.get("category_id", ""))
        except ValueError:
            raise ValueError("Kategoriyani tanlang.") from None
        if not get_db().execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone():
            raise ValueError("Kategoriyani tanlang.")
        return {
            "name": name, "description": description, "price_cents": price_cents,
            "category_id": category_id, "is_active": 1 if as_bool(form.get("is_active", "1")) else 0,
        }

    @app.route("/api/admin/products", methods=["GET"])
    @admin_api
    def api_products():
        rows = get_db().execute(
            """SELECT p.*, c.name AS category_name FROM products p
               JOIN categories c ON c.id = p.category_id
               ORDER BY c.sort_order, c.name, p.sort_order, p.name"""
        ).fetchall()
        return jsonify({"ok": True, "products": [product_dict(r) for r in rows]})

    @app.route("/api/admin/products", methods=["POST"])
    @admin_api
    def api_product_create():
        db = get_db()
        try:
            data = read_product_form()
            image = save_uploaded_image(request.files["image"]) if request.files.get("image") else ""
        except ValueError as e:
            return api_error(str(e))
        order = db.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM products WHERE category_id = ?",
                           (data["category_id"],)).fetchone()[0]
        cur = db.execute(
            """INSERT INTO products (category_id, name, description, price_cents, image, is_active, sort_order)
               VALUES (:category_id, :name, :description, :price_cents, :image, :is_active, :sort_order)""",
            {**data, "image": image, "sort_order": order},
        )
        db.commit()
        return jsonify({"ok": True, "product": product_dict(fetch_product(cur.lastrowid))}), 201

    @app.route("/api/admin/products/<int:pid>", methods=["PUT"])
    @admin_api
    def api_product_update(pid):
        db = get_db()
        existing = fetch_product(pid)
        if existing is None:
            return api_error("Mahsulot topilmadi.", 404)
        try:
            data = read_product_form()
            new_image = save_uploaded_image(request.files["image"]) if request.files.get("image") else None
        except ValueError as e:
            return api_error(str(e))

        image = existing["image"]
        if new_image is not None:
            image = new_image
        elif as_bool(request.form.get("remove_image", "0")):
            image = ""
        db.execute(
            """UPDATE products SET category_id = :category_id, name = :name, description = :description,
                      price_cents = :price_cents, is_active = :is_active, image = :image,
                      updated_at = CURRENT_TIMESTAMP WHERE id = :id""",
            {**data, "image": image, "id": pid},
        )
        db.commit()
        if image != existing["image"]:
            remove_local_image(existing["image"])
        return jsonify({"ok": True, "product": product_dict(fetch_product(pid))})

    @app.route("/api/admin/products/<int:pid>/active", methods=["PATCH"])
    @admin_api
    def api_product_toggle(pid):
        db = get_db()
        if fetch_product(pid) is None:
            return api_error("Mahsulot topilmadi.", 404)
        active = 1 if as_bool((request.get_json(silent=True) or {}).get("is_active")) else 0
        db.execute("UPDATE products SET is_active = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                   (active, pid))
        db.commit()
        return jsonify({"ok": True, "product": product_dict(fetch_product(pid))})

    @app.route("/api/admin/products/<int:pid>", methods=["DELETE"])
    @admin_api
    def api_product_delete(pid):
        db = get_db()
        existing = fetch_product(pid)
        if existing is None:
            return api_error("Mahsulot topilmadi.", 404)
        db.execute("DELETE FROM products WHERE id = ?", (pid,))
        db.commit()
        remove_local_image(existing["image"])
        return jsonify({"ok": True})

    # ----------------------------------------------------------------- admin API: settings & account

    SETTING_LIMITS = {
        "restaurant_name": 60, "tagline": 200, "address": 120, "phone": 40,
        "hours": 80, "currency_symbol": 8,
    }

    SETTING_LABELS = {
        "restaurant_name": "Restoran nomi", "tagline": "Shior", "address": "Manzil",
        "phone": "Telefon", "hours": "Ish vaqti", "currency_symbol": "Valyuta belgisi",
    }

    @app.route("/api/admin/settings", methods=["GET"])
    @admin_api
    def api_settings():
        return jsonify({"ok": True, "settings": get_settings(), "username": g.admin["username"]})

    @app.route("/api/admin/settings", methods=["PUT"])
    @admin_api
    def api_settings_update():
        payload = request.get_json(silent=True) or {}
        db = get_db()
        updates = {}
        for key, limit in SETTING_LIMITS.items():
            if key in payload:
                value = " ".join(str(payload[key]).split())
                if key == "restaurant_name" and not value:
                    return api_error("Restoran nomi boʻsh boʻlishi mumkin emas.")
                if len(value) > limit:
                    return api_error(f"{SETTING_LABELS.get(key, key)} {limit} ta belgidan oshmasligi kerak.")
                updates[key] = value
        if "currency_position" in payload:
            if payload["currency_position"] not in ("before", "after"):
                return api_error("Valyuta joylashuvi notoʻgʻri.")
            updates["currency_position"] = payload["currency_position"]
        for key, value in updates.items():
            db.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                       "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
        db.commit()
        return jsonify({"ok": True, "settings": get_settings()})

    @app.route("/api/admin/account", methods=["PUT"])
    @admin_api
    def api_account_update():
        payload = request.get_json(silent=True) or {}
        db = get_db()
        row = db.execute("SELECT * FROM admins WHERE id = ?", (g.admin["id"],)).fetchone()
        if not check_password_hash(row["password_hash"], str(payload.get("current_password", ""))):
            return api_error("Joriy parol notoʻgʻri.", 403)

        username = " ".join(str(payload.get("username") or row["username"]).split())
        if not (3 <= len(username) <= 40):
            return api_error("Login 3–40 ta belgidan iborat boʻlishi kerak.")
        clash = db.execute("SELECT 1 FROM admins WHERE username = ? AND id != ?", (username, row["id"])).fetchone()
        if clash:
            return api_error("Bu login band.", 409)

        new_password = str(payload.get("new_password") or "")
        password_hash = row["password_hash"]
        if new_password:
            if len(new_password) < 8:
                return api_error("Yangi parol kamida 8 ta belgidan iborat boʻlishi kerak.")
            password_hash = generate_password_hash(new_password)

        db.execute("UPDATE admins SET username = ?, password_hash = ? WHERE id = ?",
                   (username, password_hash, row["id"]))
        db.commit()
        if new_password:
            try:
                os.remove(app.config["CREDENTIALS_FILE"])
            except OSError:
                pass
        return jsonify({"ok": True, "username": username})


app = create_app() if __name__ == "__main__" else None

if __name__ == "__main__":
    port = app.config["PORT"]
    host = os.environ.get("HOST", "127.0.0.1")
    print(f"\n  Menyu sayti  : http://127.0.0.1:{port}/")
    print(f"  Admin panel  : http://127.0.0.1:{port}/admin\n")
    app.run(host=host, port=port, debug=False, threaded=True)
