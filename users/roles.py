from django.http import HttpRequest

from .models import User


def is_manager(user: User) -> bool:
    return user.is_authenticated and user.groups.filter(name="Менеджер").exists()


def navigation(request: HttpRequest) -> dict[str, bool]:
    return {"manager": is_manager(request.user)}
