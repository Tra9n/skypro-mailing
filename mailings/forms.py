from django import forms

from users.models import User
from .models import Mailing, Message, Recipient


class RecipientForm(forms.ModelForm):
    class Meta:
        model = Recipient
        fields = ["email", "full_name", "comment"]

    def clean_email(self) -> str:
        return self.cleaned_data["email"].lower()


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["subject", "body"]


class MailingForm(forms.ModelForm):
    class Meta:
        model = Mailing
        fields = ["start_time", "end_time", "message", "recipients"]
        widgets = {
            field: forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"})
            for field in ("start_time", "end_time")
        }
        help_texts = {"recipients": "Для выбора нескольких клиентов удерживайте Ctrl или ⌘."}

    def __init__(self, *args, owner: User, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["message"].queryset = Message.objects.filter(owner=owner)
        self.fields["recipients"].queryset = Recipient.objects.filter(owner=owner)
