import os
import re
from django.conf import settings
from django.core.exceptions import ValidationError

PIN_REGEX = re.compile(r"^\d{4}$")
ALLOWED_INVOICE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
ALLOWED_INVOICE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
}


def validate_pin_format(pin: str) -> str:
    if not isinstance(pin, str) or not PIN_REGEX.match(pin):
        raise ValidationError("PIN must be exactly 4 digits.")
    return pin


def validate_invoice_upload(uploaded_file) -> None:
    if uploaded_file is None:
        return
    max_bytes = getattr(settings, "MAX_INVOICE_UPLOAD_BYTES", 8 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        raise ValidationError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")
    ext = os.path.splitext(uploaded_file.name or "")[1].lower()
    if ext not in ALLOWED_INVOICE_EXTENSIONS:
        raise ValidationError("Unsupported file extension. Allowed: JPG, PNG, WEBP, PDF.")
    content_type = getattr(uploaded_file, "content_type", "")
    if content_type and content_type not in ALLOWED_INVOICE_CONTENT_TYPES:
        raise ValidationError("Unsupported file content type.")
