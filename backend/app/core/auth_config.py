from datetime import timedelta


ROLES = frozenset({
    "ADMIN",
    "ANALYST",
    "VIEWER",
})

MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 64

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

ARGON2_TIME_COST = 3
ARGON2_MEMORY_COST = 65536
ARGON2_PARALLELISM = 4
ARGON2_HASH_LENGTH = 32
ARGON2_SALT_LENGTH = 16

SESSION_TOKEN_BYTES = 32
CSRF_TOKEN_BYTES = 32

SESSION_LIFETIME = timedelta(hours=8)

LOGIN_ATTEMPT_WINDOW = timedelta(minutes=15)

MAX_USERNAME_FAILURES = 5
MAX_IP_FAILURES = 20

SESSION_COOKIE_NAME = "forenrecover_session"
CSRF_HEADER_NAME = "X-CSRF-Token"

TRUSTED_ORIGINS = frozenset({
    "http://127.0.0.1:5174",
    "http://localhost:5174",
    "http://127.0.0.1:4174",
    "http://localhost:4174",
    "http://127.0.0.1:8001",
    "http://localhost:8001",
})
