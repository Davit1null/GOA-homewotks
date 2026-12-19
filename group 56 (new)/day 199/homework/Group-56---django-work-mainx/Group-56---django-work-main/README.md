# Group 56 – Django project (brought up to Level 228, backend only)

One Django project that contains both halves of the course so far:

* the **template website** (`users`, `products`, `main`, `chat`) – Levels 204–212
* the **JSON API for the React Todo app** (`/api/…`, apps `todo` + `users/api.py`) – Levels 213–228

Nothing is styled (Levels 205/206 are front-end work) – only the backend logic.

## Run it

```bash
pipenv install                 # or: pip install -r requirements.txt
cd myproject
cp .env.example .env           # skip if you already have a .env - keep yours
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
python manage.py test          # 90 tests
```

The database settings default to the values that used to be hard-coded in `settings.py`
(PostgreSQL, db `Group_56`, user `postgres`). Override any of them in `.env`
(see `.env.example`). To see verification emails in the terminal instead of sending them:
`EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` in `.env`.

## Levels → where they live

| Level | What | Where |
|---|---|---|
| 204 | registration, login, profile, other users' pages, all posts, add post, remove (only yours), profile edit, likes, comments, profile picture, post image | `users/`, `products/` (a "post" is a `Product`) |
| 207 | validations on registration and add-post | `users/forms.py`, `products/forms.py` |
| 208 | email verification (code expires, 5 tries, only the password *hash* is kept in the session) | `users/verification.py`, `users/views.py` |
| 209 | Django built-in auth | `users.User(AbstractUser)` |
| 210 | global chat (polls every 3 s) | `chat/` → `/chat/` |
| 211 | `UserCreationForm`, `AuthenticationForm`, `PasswordChangeForm` | `users/forms.py`, `users/views.py` |
| 213–216, 220 | DRF Task API, `task_owner`, tasks per user | `todo/` |
| 217–219, 221 | register, login, logout, `me` | `users/api.py` |
| 224, 226 | profile edit, profile picture upload | `PATCH /api/users/me/` |
| 225 | change password | `POST /api/users/change-password/` |
| 227 | forgot / reset password | `POST /api/users/forgot-password/`, `…/reset-password/` |

Levels 222, 223 and 228 are React work (error handling, protected routes, forgot-password screens);
the API below already returns what they need.

## API (base `http://localhost:8000/api/`, session cookie auth)

Use the axios config from class: `withCredentials: true`, `xsrfCookieName: "csrftoken"`,
`xsrfHeaderName: "X-CSRFToken"`, `withXSRFToken: true`.

| Request | Body | Success | Errors |
|---|---|---|---|
| `GET users/me/` | – | `{id, first_name, last_name, username, email, profile_picture}`; **not logged in:** `{id: null, username: ''}` | – |
| `POST users/` (register) | `first_name, last_name, username, email, password` | 201 + profile | 400 + field errors |
| `POST login/` | `username, password` | 200 + profile | 400 `{error}` |
| `POST logout/` | – | 200 `{message}` | – |
| `PATCH users/me/` | JSON, or `multipart/form-data` with `profile_picture` | 200 + profile | 400 field errors / 403 |
| `POST users/change-password/` | `old_password, new_password` | 200 `{message}` | 400 `{message}` / 403 |
| `POST users/forgot-password/` | `email` | 200 `{message}` (same answer for unknown emails) | 400, 502 if the email can't be sent |
| `POST users/reset-password/` | `user_verification_code, new_password` | 200 `{message}`, user is logged in | 400 `{message}` |
| `GET/POST tasks/`, `GET/PATCH/PUT/DELETE tasks/<id>/` | `{title}` | your own tasks only | 403 logged out, 404 not yours |

## Things changed in the existing code (all had a failing test before)

* `products`: migration 0002 made `user` a plain integer while the model said ForeignKey → every
  products page crashed. New migrations `0003`/`0004` fix it. **`0003` deletes products whose owner
  doesn't exist (the old `user = 0` rows)** – products with a real owner are kept.
* `products.delete_product` called itself (name clash with the util) and anybody could delete anything;
  `product_details` looked the owner up with the *product's* id. Now POST-only and owner-only.
* `users_details.html` linked to a `delete_user` URL that doesn't exist (every user page was a 500) and
  printed the password hash. Unknown ids are now 404 instead of 500.
* `main.add_review` crashed on every review submit.
* Login never redirected after success; profile / edit / add product worked for anonymous users.
* Plain-text password was kept in the session during registration; `random` → `secrets`.
* `admin.site.register(User)` stored passwords of admin-created users unhashed → `UserAdmin`.
* `python-decouple` (and DRF, CORS, Pillow) were missing from the Pipfile.
* Logout is now a POST button (a GET link can be triggered by any other website).

## Security: please read

The `.env` in the repository you gave me contains a **real Gmail app password**. If that repository
is on GitHub, treat it as leaked: revoke it (Google Account → Security → App passwords), create a
new one, and run `git rm --cached myproject/.env` once. `.gitignore` now excludes `.env`, and the zip
intentionally does **not** contain one - keep your own.

The database password (`daviti55`) is still the *fallback default* in `settings.py`, so your project
starts without changing anything. When you want it out of the code: add `DB_PASSWORD=...` to `.env`
and delete the `default=` argument in `settings.py`. (If the repo is public it is already in git history.)
