# Oushodh example: clinic prescribing

This example is a small prescribing page for a clinic. The doctor types in a search box, picks one row (one brand in
one strength and form), adds their own dose and directions, and saves. The server keeps the prescription in SQLite.
A prescription line holds the medicine `uuid`, the product name as shown that day, and the doctor's words.

This is an example, not production software. It has no login and no real patient data: use a made-up patient
reference. The data describes medicines. It is not medical advice. The prescriber decides. The app only lists.

## Rules it shows

- The key stays on the server. It is read from `OUSHODH_API_KEY`. The page calls this server's `GET /search`, never the API.
- Store IDs, not answers. A prescription is the clinic's own record, so it keeps the `uuid`, the `product_name` as
  shown that day and the doctor's words. No generic, strength, price or monograph is saved.
- The search waits about 250 ms after typing stops and needs 2 or more letters. Search asks for 10 rows.
- No bulk collection. The page never pages through the medicine list.
- Errors. If search fails, the page says so and the doctor can try again. The error is logged.
  The SDK waits and retries on `429 rate_limited` by itself (`max_retries`, default 2). A used-up daily or
  monthly limit is not retried.
- API text is put on the page as text, never as HTML.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer. `uv run` installs the pinned packages the first time.

```sh
export OUSHODH_API_KEY=oush_...    # a free test key from https://app.oushodh.dev/sign-up
# optional: export OUSHODH_BASE_URL=http://localhost:8789
```

| Variable | Meaning |
|---|---|
| `OUSHODH_API_KEY` | Your key. Required. Keep it on the server. |
| `OUSHODH_BASE_URL` | Optional. Default `https://api.oushodh.dev`. |
| `CLINIC_DB` | Optional. SQLite file. Default `clinic.db`. |
| `PORT` | Optional. Default `8080`. |

`.env.example` lists them. The program does not read `.env` files: export the variables in your shell.

## Run

```sh
uv run clinic serve
```

Open http://127.0.0.1:8080/.

| Route | What it does |
|---|---|
| `GET /` | The prescribing page. |
| `GET /search?q=napa` | Oushodh search, limit 10, `q` at least 2 characters. |
| `POST /prescriptions` | `{"patient_ref":"demo-001","lines":[{"uuid","product_name","dose","directions"}]}`. Returns `{"id"}`. |
| `GET /prescriptions/:id` | The saved prescription as JSON. |

## Tests

```sh
uv run pytest
```

The tests use a fake client in place of the SDK. They need no network and no key.

## Links

- Integration guide: https://oushodh.dev/docs/integration
- Prescribing: https://oushodh.dev/docs/integration/prescribing
- Terms of use: https://oushodh.dev/terms-of-use
- The SDK: https://github.com/oushodh/oushodh-python

## Licence

MIT. See [LICENSE](LICENSE).
