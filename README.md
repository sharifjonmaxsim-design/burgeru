# Ember Burger House — Menu Website + Admin Panel

A view-only restaurant menu (no cart, no ordering, no payments, no customer accounts)
with a password-protected admin panel. Built with Python + Flask + SQLite.

## Start it

Double-click **`run.bat`**, or in a terminal in this folder:

```
python -m pip install -r requirements.txt
python app.py
```

| Page | Address |
|---|---|
| Customer menu | http://127.0.0.1:5000/ |
| Admin panel | http://127.0.0.1:5000/admin |

**First login:** on the first start a random admin password is created and saved to
`instance/admin_credentials.txt` (username `admin`). Log in, open **Settings → Admin login**
and choose your own password. The file deletes itself when you do.

## What the admin can do

- **Products:** add, edit, delete; upload or change the photo; change name, description,
  price and category; switch **On menu** off to hide a product without deleting it.
- **Categories:** add, rename, delete, and change the order with ▲ ▼.
  Deleting a category that still has products asks first and deletes them too.
- **Settings:** restaurant name, tagline, address, phone, opening hours, currency
  symbol and position, admin username and password.

Every change is saved to the database right away and shows on the customer menu on the next page load.

## Where things are stored

| What | Where |
|---|---|
| Products, categories, settings, admin login | `instance/menu.db` (SQLite) |
| Uploaded product photos | `uploads/` (random file names; large photos are shrunk to ≤1400 px in the browser before upload) |
| Session signing key | `instance/secret_key` |

To back up the site, copy the `instance/` and `uploads/` folders.

The starter menu (28 products in 7 categories) is written into the database on the first
start only. Its photos load from Unsplash; replace them with your own photos from the admin
panel. To start with an empty menu instead, delete `instance/menu.db` and start with
`SEED_STARTER_MENU=0`.

## Security

- Passwords are stored hashed (Werkzeug scrypt), never in plain text.
- Login is limited to 5 failed attempts per 15 minutes per IP address.
- Session cookies are HttpOnly and SameSite; sessions expire after 8 hours.
- Every admin change requires a CSRF token.
- Uploads are checked by their real content (JPG/PNG/WEBP/GIF only, max 8 MB).
- Strict Content-Security-Policy and other security headers on every page.

## Putting it online

Use a production server and HTTPS, for example:

```
pip install waitress
set SESSION_COOKIE_SECURE=1
waitress-serve --host=0.0.0.0 --port=8000 wsgi:app
```

and put it behind a web server or host that provides HTTPS.

## Tests

```
python -m unittest discover -s tests -v
```
