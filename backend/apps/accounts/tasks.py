from celery import shared_task

RETRY = {"autoretry_for": (OSError,), "retry_backoff": True, "retry_backoff_max": 600, "max_retries": 3}


@shared_task(name="accounts.password_reset_email", **RETRY)
def send_password_reset_email(email, ip):
    """Поиск учётной записи идёт здесь, а не в запросе: время ответа не выдаёт, есть ли такой email."""
    from . import services

    return services.send_password_reset(email, ip)


@shared_task(name="accounts.invite_email", **RETRY)
def send_invite_email(user_id):
    from . import services

    return services.send_invite(user_id)
