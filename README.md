# DocuSeal E-signature Django Demo App

This is a small multi-tenant app that shows how to embed [DocuSeal](https://www.docuseal.com) document signing into your
own product. Organizers sign in to their account, create events and attach waivers and agreements. Attendees open
a shared link, register and sign the documents without leaving the app.

Event registration is just the example used here. If your product has customers with their own data and users
who need to sign documents, similar implementation details apply, whether it serves lending, insurance,
healthcare, real estate, HR, legal or any other industry.

This is a reference implementation, not a production service. Use it as a starting point for your own integration.

**[Live demo](https://embed.docuseal.tech/)**

| Form builder inside the app | Signing on the registration page |
|---|---|
| ![Embedded form builder](docs/screenshots/builder.png) | ![Embedded signing form](docs/screenshots/signing.png) |

## How it works

1. Create your own account on the sign-up page.
2. Create an event and upload one or more PDFs, or reuse a document the account already has.
3. Mark the fields in the form builder. Changes are saved automatically.
4. Share the registration link.
5. An attendee opens the link, enters a name and an email, signs the document and downloads a signed copy.
6. The event page lists the attendees with their status: awaiting signature, opened or signed. For signed
   attendees the organizer can view the document in the app or download the PDF.

This multi-tenant app uses a single DocuSeal API key and a single DocuSeal user account. Access control between
tenants is implemented on the application side, while all documents created through the API and the embedded
builder and signing form are managed by that one DocuSeal account.

## Getting started

Requires Python 3.12+, Node.js and PostgreSQL 15+. The app is Django 6.1 with Django templates, Tailwind CSS v4
built by the Tailwind CLI and a few custom elements served as plain ES modules; there is no JavaScript bundler.
DocuSeal is called through the official [Python SDK](https://github.com/docusealco/docuseal-python).

```sh
cp .env.example .env              # fill in SECRET_KEY, the database URL and the DocuSeal settings
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install
createdb esignature_django_demo    # the database named in DATABASE_URL
python manage.py migrate          # creates the tables
npm run dev                       # http://localhost:8000
```

`npm run dev` runs `python manage.py runserver` together with the Tailwind CLI in watch mode. Run it as
`PORT=3000 npm run dev` to serve on another port.

The app needs the [webhook](#webhook) to work correctly: without it documents never change their status. On your machine that means running a tunnel.

The database starts empty: the first visit opens the sign-up page. Run `python manage.py seed_demo` to add three demo
accounts (password `password`) that the sign-in page then offers with one click.

### Production

With `DEBUG` unset the app expects HTTPS: the session and CSRF cookies are marked `Secure`. Static files are served
under hashed names from `staticfiles/`, which `python manage.py collectstatic` fills; the Dockerfile runs it during
the build.

```sh
docker build -t esignature-django-demo .
docker run --env-file .env -p 8000:8000 esignature-django-demo                    # applies the migrations, then starts
docker run --env-file .env esignature-django-demo python manage.py seed_demo      # creates the demo accounts
```

`DATABASE_URL` must be reachable from inside the container.

### Development

Dependencies are declared in `pyproject.toml` and pinned in `requirements.txt`. After changing them, regenerate the
pins with `uv pip compile pyproject.toml --universal -o requirements.txt`. The code is linted and formatted with
[Ruff](https://docs.astral.sh/ruff/), installed with `pip install --group dev`: `ruff check .` and
`ruff format .`.

## Configuration

| Variable | Description |
|---|---|
| `DOCUSEAL_API_KEY` | API key from the DocuSeal console. Used for API calls and to sign the embed tokens (JWT, HS256) on the server |
| `DOCUSEAL_USER_EMAIL` | Email of the DocuSeal user that owns the API key, sent as `user_email` in the builder token |
| `DOCUSEAL_HOST` | DocuSeal domain, see below. Default: `docuseal.com` |
| `DOCUSEAL_WEBHOOK_SECRET` | Optional. Value of the `X-Webhook-Secret` header sent with webhooks |
| `DOCUSEAL_WEBHOOK_HMAC_SECRET` | Optional. HMAC signing secret (`whsec_...`) used to verify the `X-Docuseal-Signature` header |
| `SECRET_KEY` | Secret that signs the session cookie. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DATABASE_URL` | PostgreSQL connection URL |
| `DEBUG` | `true` shows Django error pages. Leave it unset in production |
| `ALLOWED_HOSTS` | Comma-separated host names the app is served on. Default: any host |
| `PORT` | Port of the development server, read by `npm run dev` from the shell. Default: `8000` |

| Environment | `DOCUSEAL_HOST` | API key |
|---|---|---|
| Global | `docuseal.com` | https://console.docuseal.com/api |
| EU | `docuseal.eu` | https://console.docuseal.eu/api |
| On-Premises | `docuseal.yourdomain.com` | `https://docuseal.yourdomain.com/settings/api` |

The API URL and the embed script and form URLs are derived from `DOCUSEAL_HOST` (`config/settings.py`).

### Webhook

The webhook is required: it is the only way the app learns that a signer opened, started, signed or declined a
document, or that it expired.

In the DocuSeal console add a webhook for the `form.viewed`, `form.started`, `form.completed`, `form.declined` and
`submission.expired` events with the URL `https://your-app.example.com/webhooks/docuseal/`, then secure it under
**Security** with one or both of:

- **Secret**: a header with the key `X-Webhook-Secret` and the value of `DOCUSEAL_WEBHOOK_SECRET`.
- **HMAC**: copy the signing secret (`whsec_...`) into `DOCUSEAL_WEBHOOK_HMAC_SECRET`. The app then checks the
  `X-Docuseal-Signature` header (`<timestamp>.<HMAC-SHA256 of "<timestamp>.<raw body>">`) and rejects requests
  signed more than 5 minutes ago. See [Use webhooks](https://www.docuseal.com/resources/use-webhooks).

Each secret that is set is verified. Both are optional: webhooks only change records matched by the random
`external_id` the app assigns to each submitter, which isn't guessable, but setting a secret is still recommended.

## Documentation

- [Embedded form builder](https://www.docuseal.com/docs/embedded/builder)
- [Embedded signing form](https://www.docuseal.com/docs/embedded/form)
- [API reference](https://www.docuseal.com/docs/api?lang=python)
- [All documentation](https://www.docuseal.com/docs)

## License

[MIT](LICENSE)
