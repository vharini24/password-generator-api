"""Entry point. Refuses to start unless the mode guarantees HTTPS only."""
import os
import sys

import uvicorn

from app.config import Settings


def main() -> None:
    settings = Settings.from_env()
    if not settings.serves_only_tls():
        sys.exit("Refusing to start: set TLS_CERT and TLS_KEY (direct HTTPS) "
                 "or BEHIND_TLS_PROXY=1 (TLS terminated by a proxy in front).")

    options = dict(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8443" if settings.tls_cert else "8000")),
        access_log=False,       # uvicorn's own access log includes the query string
        server_header=False,
        proxy_headers=False,    # forwarded headers are handled explicitly in app.main
        log_level="info",
    )
    if settings.tls_cert and settings.tls_key:
        options.update(ssl_certfile=settings.tls_cert, ssl_keyfile=settings.tls_key)
    uvicorn.run("app.main:app", **options)


if __name__ == "__main__":
    main()
