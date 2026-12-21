from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from users.roles import is_manager
from .forms import MailingForm, MessageForm, RecipientForm
from .models import Attempt, Mailing, Message, Recipient
from .services import send_mailing

SECTIONS = {
    "recipients": (Recipient, RecipientForm, "Клиенты", "Клиент"),
    "messages": (Message, MessageForm, "Сообщения", "Сообщение"),
    "mailings": (Mailing, MailingForm, "Рассылки", "Рассылка"),
}


def home(request: HttpRequest) -> HttpResponse:
    now = timezone.now()
    period = Q(start_time__lte=now, end_time__gte=now)
    for condition, status in (
        (period, Mailing.Status.RUNNING),
        (Q(start_time__gt=now), Mailing.Status.CREATED),
        (Q(end_time__lt=now), Mailing.Status.FINISHED),
    ):
        Mailing.objects.filter(condition).exclude(status=status).update(status=status)
    return render(request, "home.html", {
        "total": Mailing.objects.count(),
        "active": Mailing.objects.filter(period, status=Mailing.Status.RUNNING, disabled=False).count(),
        "clients": cache.get_or_set("recipient_count", Recipient.objects.count, 60),
    })


@login_required
def records(request: HttpRequest, section: str, pk: int | None = None) -> HttpResponse:
    model, _, title, singular = SECTIONS[section]
    items = model.objects.order_by("-pk")
    if model is Message or not is_manager(request.user):
        items = items.filter(owner=request.user)
    if model is Mailing:
        items = items.select_related("message")
    context = {"section": section, "title": title, "singular": singular}
    if pk is not None:
        item = get_object_or_404(items, pk=pk)
        if model is Mailing:
            item.update_status()
        return render(request, "detail.html", {**context, "item": item})
    if model is Mailing:
        for item in items:
            item.update_status()
    return render(request, "list.html", {**context, "items": items})


@login_required
def edit(request: HttpRequest, section: str, pk: int | None = None) -> HttpResponse:
    model, form_class, _, title = SECTIONS[section]
    item = get_object_or_404(model, pk=pk, owner=request.user) if pk else None
    options = {"owner": request.user} if model is Mailing else {}
    form = form_class(request.POST if request.method == "POST" else None, instance=item, **options)
    if form.is_valid():
        form.instance.owner = request.user
        saved = form.save()
        if model is Mailing:
            saved.update_status()
        return redirect("detail", section=section, pk=saved.pk)
    return render(request, "form.html", {"form": form, "section": section, "title": title})


@login_required
def delete(request: HttpRequest, section: str, pk: int) -> HttpResponse:
    model = SECTIONS[section][0]
    item = get_object_or_404(model, pk=pk, owner=request.user)
    if request.method == "POST":
        try:
            item.delete()
        except ProtectedError:
            messages.error(request, "Сначала замените сообщение в связанных рассылках.")
            return redirect("detail", section=section, pk=pk)
        return redirect("list", section=section)
    return render(request, "delete.html", {"item": item, "section": section})


@login_required
@require_POST
def send(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(Mailing, pk=pk, owner=request.user)
    try:
        sent, failed = send_mailing(item)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.info(request, f"Отправлено писем — {sent}. Ошибок — {failed}.")
    return redirect("detail", section="mailings", pk=pk)


@login_required
@require_POST
def disable(request: HttpRequest, pk: int) -> HttpResponse:
    if not is_manager(request.user):
        raise PermissionDenied
    item = get_object_or_404(Mailing, pk=pk)
    item.disabled = True
    item.save(update_fields=["disabled"])
    return redirect("detail", section="mailings", pk=pk)


@login_required
def report(request: HttpRequest) -> HttpResponse:
    attempts = Attempt.objects.filter(mailing__owner=request.user)
    counts = attempts.aggregate(
        success=Count("pk", filter=Q(status=Attempt.Status.SUCCESS)),
        failed=Count("pk", filter=Q(status=Attempt.Status.FAILURE)),
    )
    return render(request, "report.html", {
        **counts, "sent": counts["success"],
        "attempts": attempts.select_related("mailing__message").order_by("-attempt_time"),
    })
