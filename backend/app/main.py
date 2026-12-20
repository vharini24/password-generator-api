import logging
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.cors import CORSMiddleware

from .config import Settings
from .generator import generate
from .params import ParamError, parse
from .ratelimit import RateLimiter

HSTS = "max-age=31536000; includeSubDomains"
NO_CACHE = "no-store, no-cache, must-revalidate, private"

# Access log: method, path, status, duration. The query string is never read here.
access_log = logging.getLogger("hashi.access")
if not access_log.handlers:  # stdout only: the host collects it, nothing is written to disk
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    access_log.addHandler(_handler)
    access_log.setLevel(logging.INFO)


def error(status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse({"error": code, "message": message}, status_code=status, headers=headers)


def is_https(request: Request, settings: Settings) -> bool:
    if settings.behind_tls_proxy:  # TLS ended at the proxy, which reports the original scheme
        proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return proto == "https"
    return request.url.scheme == "https"


def client_ip(request: Request, settings: Settings) -> str:
    if settings.behind_tls_proxy:  # last entry is the one our own proxy appended
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    limiter = RateLimiter(settings.rate_limit)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if not settings.serves_only_tls():
            raise RuntimeError(
                "Refusing to start: this app must not serve plain http. "
                "Set TLS_CERT and TLS_KEY, or BEHIND_TLS_PROXY=1 behind a TLS-terminating proxy."
            )
        yield

    # No docs/openapi endpoints: a smaller surface. No GZip middleware: never compress.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    async def gate(request: Request, call_next) -> Response:
        host = request.headers.get("host", "").split(":")[0].lower()
        if settings.allowed_hosts and host not in settings.allowed_hosts:
            return error(400, "INVALID_HOST", "host not allowed")
        if not is_https(request, settings):
            return RedirectResponse(str(request.url.replace(scheme="https")), status_code=301)
        if request.url.path == "/password":
            wait = limiter.check(client_ip(request, settings))
            if wait:
                return error(429, "RATE_LIMITED", f"{settings.rate_limit} requests per minute",
                             headers={"Retry-After": str(wait)})
        return await call_next(request)

    
    @app.middleware("http")
    async def guard(request: Request, call_next):
        started = time.perf_counter()
        path = request.url.path
        try:
            response = await gate(request, call_next)
        except Exception as exc:
            access_log.error("unhandled %s on %s", type(exc).__name__, path)
            response = error(500, "INTERNAL_ERROR", "internal server error")

        response.headers["Strict-Transport-Security"] = HSTS
        response.headers["X-Content-Type-Options"] = "nosniff"
        if path == "/password":
            response.headers["Cache-Control"] = NO_CACHE
            response.headers["Pragma"] = "no-cache"
        if "content-encoding" in response.headers:
            del response.headers["content-encoding"]

        access_log.info("%s %s %d %.1fms", request.method, path, response.status_code,
                        (time.perf_counter() - started) * 1000)
        return response

    # Allow the local frontend to communicate with the backend
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5500","https://strongroom-password-generator.netlify.app/"],
        allow_methods=["GET"],
        expose_headers=["Retry-After"],
        max_age=600,
    )


    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
        return error(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"),
                     "no such endpoint" if exc.status_code == 404 else "request not allowed",
                     headers=exc.headers)

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/password")
    async def password(request: Request):
        try:
            p = parse(request.query_params)
        except ParamError as exc:
            return error(400, exc.code, exc.message)
        result = generate(p.length, p.lowercase, p.uppercase, p.digits, p.symbols)
        return {"password": result.password, "length": result.length,
                "entropyBits": result.entropy_bits, "classes": result.classes}

    return app


app = create_app()
