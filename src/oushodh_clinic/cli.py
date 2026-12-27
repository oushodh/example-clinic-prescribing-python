"""clinic serve: starts the app."""

import os
import sys
from contextlib import closing

from .client import NO_KEY, make_client
from .db import connect, create
from .routes import dispatch
from .web import serve


def main():
    if sys.argv[1:] != ["serve"]:
        print("usage: clinic serve", file=sys.stderr)
        return 2
    path = os.environ.get("CLINIC_DB") or "clinic.db"
    create(path).close()
    client = make_client()
    if client is None:
        print(NO_KEY)

    def app(*request):
        with closing(connect(path)) as db:  # one connection a request: threads do not share one
            return dispatch(db, client, *request)

    host, port = os.environ.get("HOST") or "127.0.0.1", int(os.environ.get("PORT") or 8080)
    server = serve(host, port, app)
    print(f"Prescriptions on http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
