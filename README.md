# Oushodh starter: clinic prescribing (Python)

A small prescription app in plain Python, without a web framework: the prescriber finds a medicine through the Oushodh
API, writes the dose and the directions, and saves. The app lists medicines. The prescriber decides.

## Start in 3 steps

You need [uv](https://docs.astral.sh/uv/). It finds Python 3.10 or newer, or downloads it.

1. Get the code and make your `.env` file.

   ```sh
   git clone https://github.com/oushodh/example-clinic-prescribing-python.git
   cd example-clinic-prescribing-python
   cp .env.example .env
   ```

2. Get a free key at https://app.oushodh.dev/keys and put it in `.env`, after `OUSHODH_API_KEY=`.

3. Start the app, then open http://127.0.0.1:8080. The first start also installs the packages.

   ```sh
   uv run --env-file .env clinic serve
   ```

The first start adds one prescription. Without a key the app still starts, and its pages say what to do.

## What you get

| Route | What it does |
|---|---|
| `GET /` | The form, with a search box, and the last 20 prescriptions. |
| `POST /prescriptions` | Saves one: `{"patient_ref":"case 1","lines":[{"uuid":"...","product_name":"...","dose":"...","directions":"..."}]}`. |
| `GET /prescriptions/1` | A page in a browser, with the medicine details read again each time. JSON for a program. |
| `GET /search?q=napa` | Search for the box: 3 letters or more, 10 rows at most. |

## How it works

- **The SDK makes the calls.** The app uses `oushodh` (https://oushodh.dev/docs/sdks), with one client in `client.py`.
- **The key stays on the server**, in `OUSHODH_API_KEY`. The browser talks to this server only.
- **IDs are saved, answers are not.** A prescription is the clinic's own record, so each line keeps the medicine `uuid`,
  the name as it was shown that day, and the prescriber's words. Nothing else from an answer is saved. When two records
  were merged, the API answers with another `uuid`, and the app saves that one.
- **Details are read live**, up to 10 medicines a call. Each medicine counts as one request. A field that is `null` is
  left out.
- **The app never shows, suggests or checks a dose.** It keeps the words that the prescriber typed.
- **No real patient data.** The patient reference is free text. Use a case number, not a name.
- **Errors.** Saving never calls the API. When the API cannot answer, the page shows the saved prescription. The log has
  the status, the error code and the `X-Request-Id`.
- **A page does not wait long.** By default the SDK tries again after a `5xx`, a network error or a `429 rate_limited`,
  and waits the whole `Retry-After`, which can be a minute. A person is waiting for the page, so this app sets
  `timeout=8.0` and `max_retries=0`: one try, then the saved prescription. A command that nobody waits for should keep the
  retries on.
- **Every value is escaped** before it goes into HTML, and a request that another site sends is refused.

## Where to change things

The files are in `src/oushodh_clinic/`.

| I want to… | File |
|---|---|
| Change the timeout, the retries or the log | `client.py` |
| Add a route, or change what the form checks | `routes.py` |
| Add a column, or use another database | `db.py` |
| Change a page | `pages.py` |
| Change how a line is added and saved | `static/prescription.js` |
| Change the search box | `static/medicine-search.js` |
| Change the colours and the layout | `static/style.css` |

## Tests

```sh
uv run pytest                  # no network and no key: a fake stands in for the API
uvx ruff@0.17.4 check          # style, and common mistakes
```

## Put it online

Set these variables on the server:

| Variable | Meaning |
|---|---|
| `OUSHODH_API_KEY` | Required. Use the key of a production app for live traffic. |
| `CLINIC_DB` | The SQLite file, on a disk that is kept when the app restarts. Default `clinic.db` in this folder. |
| `PORT` | Optional. Default `8080`. |
| `HOST` | Optional. Default `127.0.0.1`, for a proxy on the same machine. Use `0.0.0.0` when the proxy is on another one. |
| `OUSHODH_BASE_URL` | Optional. Default `https://api.oushodh.dev`. |

Then run:

```sh
uv run --frozen --no-dev clinic serve
```

Three things to do first:

- This starter has no sign-in. Put your own in front of the whole app, or anyone can read every prescription.
- `/search` spends your requests. Limit how often one visitor can call it.
- It uses Python's own `http.server`, which Python does not recommend for production. Keep it behind an HTTPS proxy that
  passes the `Host` header on (the check on `POST` compares it with `Origin`), or call `dispatch()` in `routes.py` from the
  web framework you use.

## Limits

- How many requests a plan has: https://oushodh.dev/docs/rate-limits
- What you may store: https://oushodh.dev/docs/what-you-may-store

## Links

- This example: https://oushodh.dev/docs/integration/prescribing
- Integration guide: https://oushodh.dev/docs/integration
- The SDK: https://oushodh.dev/docs/sdks
- Error codes: https://oushodh.dev/docs/errors
- Terms of use: https://oushodh.dev/terms-of-use

Not medical advice: the data describes medicines.
