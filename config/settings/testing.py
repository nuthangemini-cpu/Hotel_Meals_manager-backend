from .base import *  # noqa: F401, F403

DEBUG = False
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",  # Fast hashing for automated tests only
]

# Use SQLite in-memory/temp DB for isolated test runs unless DB_TEST_MYSQL=1
if os.environ.get("DB_TEST_MYSQL", "0") != "1":  # noqa: F405
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        "anon": "1000/minute",
        "user": "1000/minute",
        "pin_login": "100/minute",
    },
}
