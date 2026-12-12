"""Одноразовые ссылки на установку пароля: сброс и приглашение.

Токен ничего не хранит в БД: это HMAC от текущего хеша пароля, email и времени входа. Поэтому ссылка
перестаёт действовать после установки пароля, смены email, деактивации или любого входа в систему.
"""

from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.http import base36_to_int, urlsafe_base64_decode, urlsafe_base64_encode


class _LinkToken(PasswordResetTokenGenerator):
    def __init__(self, purpose, timeout_setting):
        super().__init__()
        self.key_salt = f"crm.accounts.links.{purpose}"
        self.timeout_setting = timeout_setting

    @property
    def timeout(self):
        return getattr(settings, self.timeout_setting)

    def _make_hash_value(self, user, timestamp):
        return f"{super()._make_hash_value(user, timestamp)}{user.is_active}"

    def check_token(self, user, token):
        # базовая проверка знает только общий PASSWORD_RESET_TIMEOUT; у каждой ссылки срок свой
        if not super().check_token(user, token):
            return False
        issued = base36_to_int(token.split("-")[0])
        return self._num_seconds(self._now()) - issued <= self.timeout


reset_token = _LinkToken("reset", "PASSWORD_LINK_RESET_SECONDS")
invite_token = _LinkToken("invite", "PASSWORD_LINK_INVITE_SECONDS")


def build_link(user, generator):
    """Данные - во фрагменте: он не уходит на сервер, не попадает в логи nginx и в Referer."""
    uid = urlsafe_base64_encode(str(user.pk).encode())
    return f"{settings.FRONTEND_URL.rstrip('/')}/set-password#uid={uid}&token={generator.make_token(user)}"


def user_pk_from_uid(uid):
    try:
        return urlsafe_base64_decode(uid).decode()
    except (ValueError, UnicodeDecodeError):
        return None
