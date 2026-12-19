from rest_framework.throttling import AnonRateThrottle


class PinLoginRateThrottle(AnonRateThrottle):
    scope = "pin_login"
