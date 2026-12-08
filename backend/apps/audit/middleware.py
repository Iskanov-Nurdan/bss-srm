import contextvars

from apps.common.utils import client_ip

_ctx = contextvars.ContextVar("audit_request_ctx", default=None)


def current_request_context():
    return _ctx.get() or {"ip": None, "user_agent": ""}


class RequestContextMiddleware:
    """Кладёт ip и user-agent в contextvar для audit.services.log()."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _ctx.set(
            {"ip": client_ip(request), "user_agent": request.META.get("HTTP_USER_AGENT", "")[:255]}
        )
        try:
            return self.get_response(request)
        finally:
            _ctx.reset(token)
