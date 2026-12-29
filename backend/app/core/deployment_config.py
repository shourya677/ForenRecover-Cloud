"""Explicit configuration for restricted cloud demonstrations."""

import os
import re

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit


PROJECT_ROOT = Path(__file__).resolve().parents[3]

LOCAL_HOSTS = (
    "localhost",
    "127.0.0.1",
    "testserver",
)

LOCAL_ORIGINS = frozenset({
    "http://127.0.0.1:5174",
    "http://localhost:5174",
    "http://127.0.0.1:4174",
    "http://localhost:4174",
    "http://127.0.0.1:8001",
    "http://localhost:8001",
})


class DeploymentConfigurationError(RuntimeError):
    """Invalid or incomplete deployment configuration."""


@dataclass(frozen=True)
class DeploymentSettings:

    mode: str
    public_url: str | None
    allowed_hosts: tuple[str, ...]
    trusted_origins: frozenset[str]
    cookie_secure: bool
    demo_read_only: bool
    api_documentation_enabled: bool
    runtime_root: Path
    port: int

    demo_username: str | None = None

    demo_password: str | None = field(
        default=None,
        repr=False,
        compare=False,
    )

    @property
    def cloud_demo(self) -> bool:
        return self.mode == "cloud-demo"


def validate_public_url(value: str) -> tuple[str, str]:

    if not value or value != value.strip():
        raise DeploymentConfigurationError(
            "An exact HTTPS public URL is required."
        )

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port

    except ValueError:
        raise DeploymentConfigurationError(
            "Invalid public URL."
        ) from None

    if (
        parsed.scheme != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or port is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise DeploymentConfigurationError(
            "Public URL must be a canonical HTTPS origin."
        )

    if not re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"\.onrender\.com",
        hostname,
    ):
        raise DeploymentConfigurationError(
            "An exact onrender.com hostname is required."
        )

    origin = f"https://{hostname}"

    if value != origin:
        raise DeploymentConfigurationError(
            "Public URL is not canonical."
        )

    return origin, hostname


def load_settings(
    environ: Mapping[str, str] | None = None,
) -> DeploymentSettings:

    env = os.environ if environ is None else environ

    mode = env.get("FORENRECOVER_MODE", "local")

    if mode not in {"local", "cloud-demo"}:
        raise DeploymentConfigurationError(
            "Unsupported deployment mode."
        )

    if env.get("RENDER") and mode != "cloud-demo":
        raise DeploymentConfigurationError(
            "Render requires explicit cloud-demo mode."
        )

    raw_port = env.get(
        "PORT",
        "10000" if mode == "cloud-demo" else "8001",
    )

    if not re.fullmatch(r"[0-9]{1,5}", raw_port):
        raise DeploymentConfigurationError(
            "Invalid service port."
        )

    port = int(raw_port)

    if not 1 <= port <= 65535:
        raise DeploymentConfigurationError(
            "Invalid service port."
        )

    if mode == "local":

        return DeploymentSettings(
            mode=mode,
            public_url=None,
            allowed_hosts=LOCAL_HOSTS,
            trusted_origins=LOCAL_ORIGINS,
            cookie_secure=False,
            demo_read_only=False,
            api_documentation_enabled=True,
            runtime_root=PROJECT_ROOT / "lab",
            port=port,
        )

    origin, hostname = validate_public_url(
        env.get("FORENRECOVER_PUBLIC_URL", "")
    )

    username = env.get(
        "FORENRECOVER_DEMO_USERNAME",
        "",
    )

    password = env.get(
        "FORENRECOVER_DEMO_PASSWORD",
        "",
    )

    if not re.fullmatch(
        r"[a-z0-9][a-z0-9_.-]{2,63}",
        username,
    ):
        raise DeploymentConfigurationError(
            "Invalid or missing demo username."
        )

    if username in {
        "admin",
        "root",
        "forenrecover-admin",
    }:
        raise DeploymentConfigurationError(
            "Reserved demo username."
        )

    if (
        not 16 <= len(password) <= 128
        or password != password.strip()
        or any(ord(char) < 32 for char in password)
        or password.casefold() == username.casefold()
    ):
        raise DeploymentConfigurationError(
            "Invalid or missing demo password."
        )

    return DeploymentSettings(
        mode=mode,
        public_url=origin,
        allowed_hosts=(hostname,),
        trusted_origins=frozenset({origin}),
        cookie_secure=True,
        demo_read_only=True,
        api_documentation_enabled=False,
        runtime_root=(
            PROJECT_ROOT /
            "lab" /
            "recovery_workspace" /
            "cloud-demo"
        ),
        port=port,
        demo_username=username,
        demo_password=password,
    )
