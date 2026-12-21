from smtplib import SMTPException

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import RegisterForm
from .models import User
from .roles import is_manager


def register(request: HttpRequest) -> HttpResponse:
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        user = form.save(commit=False)
        user.is_active = False
        try:
            with transaction.atomic():
                user.save()
                token = default_token_generator.make_token(user)
                path = reverse("activate", args=[user.pk, token])
                user.email_user("Подтверждение регистрации", request.build_absolute_uri(path))
        except (SMTPException, OSError):
            form.add_error(None, "Не удалось отправить письмо. Повторите попытку позже.")
        else:
            messages.success(request, "Подтвердите регистрацию по ссылке из письма.")
            return redirect("login")
    return render(request, "form.html", {"form": form, "title": "Регистрация", "button": "Зарегистрироваться"})


def activate(request: HttpRequest, pk: int, token: str) -> HttpResponse:
    user = get_object_or_404(User, pk=pk)
    if default_token_generator.check_token(user, token) and User.objects.filter(
        pk=pk, blocked=False, is_active=False
    ).update(is_active=True):
        messages.success(request, "Почта подтверждена. Теперь можно войти.")
    else:
        messages.error(request, "Ссылка недействительна.")
    return redirect("login")


@login_required
def users(request: HttpRequest) -> HttpResponse:
    if not is_manager(request.user):
        raise PermissionDenied
    return render(request, "users.html", {"accounts": User.objects.order_by("username")})


@login_required
@require_POST
def block(request: HttpRequest, pk: int) -> HttpResponse:
    if not is_manager(request.user) or pk == request.user.pk:
        raise PermissionDenied
    account = get_object_or_404(User, pk=pk)
    account.blocked = True
    account.is_active = False
    account.save(update_fields=["blocked", "is_active"])
    return redirect("users")
