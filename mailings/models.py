from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone


class Owned(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        abstract = True


class Recipient(Owned):
    email = models.EmailField("Email", unique=True)
    full_name = models.CharField("Ф. И. О.", max_length=255)
    comment = models.TextField("Комментарий", blank=True)

    def __str__(self) -> str:
        return f"{self.full_name} ({self.email})"


@receiver(post_save, sender=Recipient)
@receiver(post_delete, sender=Recipient)
def clear_recipient_count(**kwargs) -> None:
    cache.delete("recipient_count")


class Message(Owned):
    subject = models.CharField("Тема письма", max_length=255)
    body = models.TextField("Тело письма")

    def __str__(self) -> str:
        return self.subject


class Mailing(Owned):
    class Status(models.TextChoices):
        CREATED = "Создана"
        RUNNING = "Запущена"
        FINISHED = "Завершена"

    start_time = models.DateTimeField("Начало отправки")
    end_time = models.DateTimeField("Окончание отправки")
    status = models.CharField(max_length=12, choices=Status, default=Status.CREATED, editable=False)
    message = models.ForeignKey(Message, verbose_name="Сообщение", on_delete=models.PROTECT)
    recipients = models.ManyToManyField(Recipient, verbose_name="Получатели")
    disabled = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.message.subject

    def clean(self) -> None:
        if self.start_time and self.start_time < timezone.now():
            raise ValidationError({"start_time": "Начало не может быть в прошлом."})
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError({"end_time": "Окончание должно быть позже начала."})

    def update_status(self, now: datetime | None = None) -> str:
        now = now or timezone.now()
        if now < self.start_time:
            status = self.Status.CREATED
        elif now <= self.end_time:
            status = self.Status.RUNNING
        else:
            status = self.Status.FINISHED
        if status != self.status:
            self.status = status
            self.save(update_fields=["status"])
        return status


class Attempt(models.Model):
    class Status(models.TextChoices):
        SUCCESS = "Успешно"
        FAILURE = "Не успешно"

    attempt_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=Status)
    server_response = models.TextField()
    mailing = models.ForeignKey(Mailing, on_delete=models.CASCADE, related_name="attempts")
