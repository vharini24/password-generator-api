"""Runtime settings, read once from environment variables (no secrets involved)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    rate_limit: int = 30                 # requests per minute per IP on /password
    behind_tls_proxy: bool = False       # True only when a proxy in front terminates TLS
    tls_cert: str | None = None          # path to certificate (direct HTTPS mode)
    tls_key: str | None = None           # path to private key (direct HTTPS mode)
    allowed_hosts: tuple[str, ...] = ()  # optional Host header allow-list

    @classmethod
    def from_env(cls) -> "Settings":
        hosts = os.environ.get("ALLOWED_HOSTS", "")
        return cls(
            rate_limit=int(os.environ.get("RATE_LIMIT_PER_MIN", "30")),
            behind_tls_proxy=os.environ.get("BEHIND_TLS_PROXY") == "1",
            tls_cert=os.environ.get("TLS_CERT") or None,
            tls_key=os.environ.get("TLS_KEY") or None,
            allowed_hosts=tuple(h.strip().lower() for h in hosts.split(",") if h.strip()),
        )

    def serves_only_tls(self) -> bool:
        """The only two acceptable modes: we hold the TLS keys, or a TLS proxy was declared."""
        return self.behind_tls_proxy or bool(self.tls_cert and self.tls_key)
