from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField("Электронная почта", unique=True)
    blocked = models.BooleanField(default=False)
