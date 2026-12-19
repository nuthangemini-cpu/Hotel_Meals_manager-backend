import os
from .base import *  # noqa: F401, F403

DEBUG = False

if SECRET_KEY.startswith("django-insecure-") or len(SECRET_KEY) < 32:  # noqa: F405
    raise RuntimeError("A strong production DJANGO_SECRET_KEY (>=32 chars, non-insecure) must be set.")

if "*" in ALLOWED_HOSTS:  # noqa: F405
    raise RuntimeError("Wildcard '*' in ALLOWED_HOSTS is not permitted in production.")

# Railway TLS termination reverse proxy
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

# Cookie & Cross-Origin Settings (defaults to SameSite=None for separate Railway domains;
# set SESSION_COOKIE_SAMESITE=Lax and SESSION_COOKIE_DOMAIN=.yourdomain.com for shared parent domain)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "None")
CSRF_COOKIE_SAMESITE = os.environ.get("CSRF_COOKIE_SAMESITE", "None")
SESSION_COOKIE_DOMAIN = os.environ.get("SESSION_COOKIE_DOMAIN") or None
CSRF_COOKIE_DOMAIN = os.environ.get("CSRF_COOKIE_DOMAIN") or None

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "True").lower() == "true"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
