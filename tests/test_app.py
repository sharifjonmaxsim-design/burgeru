"""End-to-end tests for the public menu and the admin API.

Run:  python -m unittest discover -s tests -v
"""
import io
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

PNG_1PX = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
           b"\x89\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82")


class BaseCase(unittest.TestCase):
    seed = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["ADMIN_PASSWORD"] = "correct-horse-1"
        self.app = create_app({
            "TESTING": True,
            "DATABASE": os.path.join(self.tmp, "test.db"),
            "UPLOAD_FOLDER": os.path.join(self.tmp, "uploads"),
            "CREDENTIALS_FILE": os.path.join(self.tmp, "creds.txt"),
            "SEED_STARTER_MENU": self.seed,
        })
        self.client = self.app.test_client()

    def tearDown(self):
        os.environ.pop("ADMIN_PASSWORD", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers
    def csrf_from(self, html):
        m = re.search(r'name="csrf[-_]token" (?:content|value)="([^"]+)"', html)
        self.assertIsNotNone(m, "csrf token not found")
        return m.group(1)

    def login(self, username="admin", password="correct-horse-1"):
        page = self.client.get("/admin/login").get_data(as_text=True)
        token = self.csrf_from(page)
        return self.client.post("/admin/login", data={"username": username, "password": password, "csrf_token": token})

    def admin_token(self):
        self.assertEqual(self.login().status_code, 302)
        return self.csrf_from(self.client.get("/admin").get_data(as_text=True))

    def api(self, method, url, token, json=None, data=None):
        return self.client.open(url, method=method, json=json, data=data,
                                headers={"X-CSRF-Token": token},
                                content_type=None if json is not None else ("multipart/form-data" if data else None))


class PublicMenuTests(BaseCase):
    seed = True

    def test_menu_renders_all_seed_categories(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for cat in ["Burgerlar", "Chizburgerlar", "Tovuqli burgerlar", "Kombo setlar", "Ichimliklar", "Kartoshka fri", "Souslar"]:
            self.assertIn(f">{cat}</h3>", html)
        self.assertIn("Klassik Ember", html)
        self.assertIn('href="/admin/login"', html)  # admin kirish tugmasi
        self.assertIn("$8.90", html)

    def test_public_site_has_no_ordering(self):
        html = self.client.get("/").get_data(as_text=True).lower()
        for word in ["add to cart", "checkout", "basket", "place order", "sign up", "register"]:
            self.assertNotIn(word, html)

    def test_public_json(self):
        data = self.client.get("/api/menu").get_json()
        self.assertEqual(len(data["categories"]), 7)

    def test_security_headers(self):
        res = self.client.get("/")
        self.assertIn("default-src 'self'", res.headers["Content-Security-Policy"])
        self.assertEqual(res.headers["X-Frame-Options"], "DENY")

    def test_404(self):
        self.assertEqual(self.client.get("/nope").status_code, 404)


class LegacyEnglishMigrationTests(BaseCase):
    seed = True

    def test_untouched_english_rows_become_uzbek_but_edits_are_kept(self):
        import sqlite3
        from database import init_db
        db = sqlite3.connect(self.app.config["DATABASE"])
        db.execute("UPDATE categories SET name = 'Burgers' WHERE name = 'Burgerlar'")
        db.execute("UPDATE products SET name = 'Classic Ember', description = ? WHERE name = 'Klassik Ember'",
                   ("Flame-grilled beef patty, crisp lettuce, tomato, red onion, pickles and Ember sauce on a toasted brioche bun.",))
        db.execute("UPDATE products SET name = 'Smoky BBQ Stack', description = 'My own text' WHERE name = 'Dudlangan BBQ'")
        db.commit(); db.close()
        init_db(self.app)
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn(">Burgerlar</h3>", html)
        self.assertIn("Klassik Ember", html)
        self.assertIn("Smoky BBQ Stack", html)  # admin edited -> untouched
        self.assertIn("My own text", html)


class AdminPasswordEnvTests(BaseCase):

    def test_changed_env_password_is_applied_once(self):
        from database import init_db
        t = self.admin_token()
        # Admin changes password in the panel; restart with same env keeps it.
        self.api("PUT", "/api/admin/account", t, json={"current_password": "correct-horse-1", "new_password": "panelpass1"})
        init_db(self.app)
        self.client.post("/admin/logout", data={"csrf_token": t})
        self.assertEqual(self.login("admin", "panelpass1").status_code, 302)
        self.client.get("/")
        # New env value -> applied on next start.
        os.environ["ADMIN_PASSWORD"] = "brand-new-pass-9"
        init_db(self.app)
        self.client.get("/")
        self.client.post("/admin/logout", data={"csrf_token": self.csrf_from(self.client.get("/admin").get_data(as_text=True))})
        self.assertEqual(self.login("admin", "panelpass1").status_code, 401)
        self.assertEqual(self.login("admin", "brand-new-pass-9").status_code, 302)
        settings = self.api("GET", "/api/admin/settings", "x").get_json()["settings"]
        self.assertNotIn("admin_password_env", settings)


class AuthTests(BaseCase):

    def test_admin_requires_login(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.client.get("/api/admin/products").status_code, 401)
        self.assertEqual(self.client.post("/api/admin/categories", json={"name": "x"}).status_code, 401)

    def test_wrong_password_rejected(self):
        res = self.login(password="nope")
        self.assertEqual(res.status_code, 401)
        self.assertIn("Login yoki parol noto", res.get_data(as_text=True))

    def test_login_logout(self):
        self.assertEqual(self.login().status_code, 302)
        html = self.client.get("/admin").get_data(as_text=True)
        self.assertIn("Admin panel", html)
        token = self.csrf_from(html)
        self.client.post("/admin/logout", data={"csrf_token": token})
        self.assertEqual(self.client.get("/admin").status_code, 302)

    def test_login_needs_csrf(self):
        res = self.client.post("/admin/login", data={"username": "admin", "password": "correct-horse-1"})
        self.assertEqual(res.status_code, 401)

    def test_api_needs_csrf(self):
        self.login()
        res = self.client.post("/api/admin/categories", json={"name": "Desserts"})
        self.assertEqual(res.status_code, 403)

    def test_brute_force_lockout(self):
        for _ in range(5):
            self.login(password="bad")
        res = self.login()  # correct password, but locked out
        self.assertEqual(res.status_code, 401)
        self.assertIn("Juda ko", res.get_data(as_text=True))

    def test_change_password(self):
        t = self.admin_token()
        res = self.api("PUT", "/api/admin/account", t, json={"current_password": "wrong", "new_password": "newpassword1"})
        self.assertEqual(res.status_code, 403)
        res = self.api("PUT", "/api/admin/account", t, json={"current_password": "correct-horse-1", "new_password": "short"})
        self.assertEqual(res.status_code, 400)
        res = self.api("PUT", "/api/admin/account", t, json={
            "current_password": "correct-horse-1", "new_password": "newpassword1", "username": "chef"})
        self.assertEqual(res.status_code, 200)
        self.client.post("/admin/logout", data={"csrf_token": t})
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login("chef", "newpassword1").status_code, 302)


class CategoryTests(BaseCase):

    def test_category_crud(self):
        t = self.admin_token()
        res = self.api("POST", "/api/admin/categories", t, json={"name": "Burgers"})
        self.assertEqual(res.status_code, 201)
        cid = res.get_json()["id"]
        self.assertEqual(self.api("POST", "/api/admin/categories", t, json={"name": "burgers"}).status_code, 409)
        self.assertEqual(self.api("POST", "/api/admin/categories", t, json={"name": "  "}).status_code, 400)

        res = self.api("PUT", f"/api/admin/categories/{cid}", t, json={"name": "Smash Burgers"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["categories"][0]["name"], "Smash Burgers")
        self.assertEqual(res.get_json()["categories"][0]["slug"], "smash-burgers")

        res = self.api("DELETE", f"/api/admin/categories/{cid}", t)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["categories"], [])

    def test_reorder(self):
        t = self.admin_token()
        a = self.api("POST", "/api/admin/categories", t, json={"name": "A"}).get_json()["id"]
        b = self.api("POST", "/api/admin/categories", t, json={"name": "B"}).get_json()["id"]
        res = self.api("POST", "/api/admin/categories/reorder", t, json={"ids": [b, a]})
        self.assertEqual([c["name"] for c in res.get_json()["categories"]], ["B", "A"])
        self.assertEqual(self.api("POST", "/api/admin/categories/reorder", t, json={"ids": [a]}).status_code, 409)

    def test_delete_category_with_products_needs_confirmation(self):
        t = self.admin_token()
        cid = self.api("POST", "/api/admin/categories", t, json={"name": "Fries"}).get_json()["id"]
        res = self.api("POST", "/api/admin/products", t, data={
            "name": "Fries", "price": "3.5", "category_id": str(cid),
            "image": (io.BytesIO(PNG_1PX), "f.png")})
        image = res.get_json()["product"]["image"]
        self.assertTrue(os.path.exists(os.path.join(self.app.config["UPLOAD_FOLDER"], image)))

        res = self.api("DELETE", f"/api/admin/categories/{cid}", t)
        self.assertEqual(res.status_code, 409)
        self.assertTrue(res.get_json()["needs_confirm"])

        res = self.api("DELETE", f"/api/admin/categories/{cid}?with_products=1", t)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.api("GET", "/api/admin/products", t).get_json()["products"], [])
        self.assertFalse(os.path.exists(os.path.join(self.app.config["UPLOAD_FOLDER"], image)))


class ProductTests(BaseCase):

    def setUp(self):
        super().setUp()
        self.t = self.admin_token()
        self.cid = self.api("POST", "/api/admin/categories", self.t, json={"name": "Burgers"}).get_json()["id"]
        self.cid2 = self.api("POST", "/api/admin/categories", self.t, json={"name": "Drinks"}).get_json()["id"]

    def create(self, **over):
        data = {"name": "Classic", "description": "Beef", "price": "8,90", "category_id": str(self.cid), "is_active": "1"}
        data.update(over)
        return self.api("POST", "/api/admin/products", self.t, data=data)

    def test_create_and_show_on_public_menu(self):
        res = self.create(image=(io.BytesIO(PNG_1PX), "burger.png"))
        self.assertEqual(res.status_code, 201)
        p = res.get_json()["product"]
        self.assertEqual(p["price_cents"], 890)
        self.assertTrue(p["image"].endswith(".png"))

        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Classic", html)
        self.assertIn("$8.90", html)
        self.assertIn(f"/uploads/{p['image']}", html)
        img = self.client.get(f"/uploads/{p['image']}")
        self.assertEqual(img.status_code, 200)
        self.assertEqual(img.data, PNG_1PX)
        img.close()

    def test_webp_upload_served_as_image(self):
        webp = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 20
        p = self.create(image=(io.BytesIO(webp), "x.webp")).get_json()["product"]
        self.assertTrue(p["image"].endswith(".webp"))
        res = self.client.get(f"/uploads/{p['image']}")
        self.assertEqual(res.mimetype, "image/webp")
        res.close()

    def test_validation(self):
        self.assertEqual(self.create(name="").status_code, 400)
        self.assertEqual(self.create(price="abc").status_code, 400)
        self.assertEqual(self.create(price="-1").status_code, 400)
        self.assertEqual(self.create(category_id="9999").status_code, 400)
        bad = self.create(image=(io.BytesIO(b"<script>alert(1)</script>"), "evil.png"))
        self.assertEqual(bad.status_code, 400)
        self.assertIn("JPG, PNG", bad.get_json()["error"])

    def test_edit_everything(self):
        pid = self.create(image=(io.BytesIO(PNG_1PX), "a.png")).get_json()["product"]["id"]
        old_image = self.api("GET", "/api/admin/products", self.t).get_json()["products"][0]["image"]
        res = self.api("PUT", f"/api/admin/products/{pid}", self.t, data={
            "name": "Lemonade", "description": "Fresh", "price": "3.80", "category_id": str(self.cid2),
            "is_active": "1", "image": (io.BytesIO(PNG_1PX), "b.png")})
        self.assertEqual(res.status_code, 200)
        p = res.get_json()["product"]
        self.assertEqual((p["name"], p["description"], p["price_cents"], p["category_id"]), ("Lemonade", "Fresh", 380, self.cid2))
        self.assertNotEqual(p["image"], old_image)
        self.assertFalse(os.path.exists(os.path.join(self.app.config["UPLOAD_FOLDER"], old_image)))

        # Saving without a new file keeps the image; remove_image clears it.
        res = self.api("PUT", f"/api/admin/products/{pid}", self.t, data={
            "name": "Lemonade", "price": "3.80", "category_id": str(self.cid2)})
        self.assertEqual(res.get_json()["product"]["image"], p["image"])
        res = self.api("PUT", f"/api/admin/products/{pid}", self.t, data={
            "name": "Lemonade", "price": "3.80", "category_id": str(self.cid2), "remove_image": "1"})
        self.assertEqual(res.get_json()["product"]["image"], "")

    def test_toggle_hides_from_public_menu(self):
        pid = self.create(name="Secret Burger").get_json()["product"]["id"]
        self.assertIn("Secret Burger", self.client.get("/").get_data(as_text=True))
        res = self.api("PATCH", f"/api/admin/products/{pid}/active", self.t, json={"is_active": False})
        self.assertFalse(res.get_json()["product"]["is_active"])
        self.assertNotIn("Secret Burger", self.client.get("/").get_data(as_text=True))
        self.api("PATCH", f"/api/admin/products/{pid}/active", self.t, json={"is_active": True})
        self.assertIn("Secret Burger", self.client.get("/").get_data(as_text=True))

    def test_delete(self):
        pid = self.create(name="Gone Burger").get_json()["product"]["id"]
        self.assertEqual(self.api("DELETE", f"/api/admin/products/{pid}", self.t).status_code, 200)
        self.assertEqual(self.api("DELETE", f"/api/admin/products/{pid}", self.t).status_code, 404)
        self.assertNotIn("Gone Burger", self.client.get("/").get_data(as_text=True))

    def test_html_is_escaped(self):
        self.create(name="<img src=x onerror=alert(1)>")
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("<img src=x onerror", html)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", html)

    def test_settings_change_public_page(self):
        res = self.api("PUT", "/api/admin/settings", self.t, json={
            "restaurant_name": "Burger Lab", "currency_symbol": "so'm", "currency_position": "after"})
        self.assertEqual(res.status_code, 200)
        self.create(price="45000")
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Burger Lab", html)
        self.assertIn("45 000 so&#39;m", html)
        self.assertEqual(self.api("PUT", "/api/admin/settings", self.t, json={"restaurant_name": ""}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
