from django.conf import settings
from django.core.mail import send_mail

from .models import Attempt, Mailing


def send_mailing(mailing: Mailing) -> tuple[int, int]:
    if mailing.update_status() != Mailing.Status.RUNNING or mailing.disabled:
        raise ValueError("Отправка разрешена только для активной рассылки.")
    recipients = list(mailing.recipients.filter(owner=mailing.owner))
    if not recipients:
        raise ValueError("В рассылке нет получателей.")
    success = 0
    for recipient in recipients:
        try:
            count = send_mail(
                mailing.message.subject, mailing.message.body,
                settings.DEFAULT_FROM_EMAIL, [recipient.email],
            )
        except Exception as error:
            status = Attempt.Status.FAILURE
            response = str(error) or type(error).__name__
        else:
            status = Attempt.Status.SUCCESS if count else Attempt.Status.FAILURE
            response = f"send_mail вернул {count}"
            success += int(bool(count))
        Attempt.objects.create(mailing=mailing, status=status, server_response=response)
    return success, len(recipients) - success
