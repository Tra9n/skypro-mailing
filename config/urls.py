from django.contrib.auth import views as auth
from django.urls import path, register_converter
from django.views.decorators.cache import cache_page
from django.views.generic import TemplateView

from mailings import views
from users import views as accounts


class Section:
    regex = "recipients|messages|mailings"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


register_converter(Section, "section")
stylesheet = TemplateView.as_view(template_name="style.css", content_type="text/css")

urlpatterns = [
    path("", views.home, name="home"),
    path("style.css", cache_page(3600)(stylesheet), name="style"),
    path("accounts/login/", auth.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth.LogoutView.as_view(), name="logout"),
    path("accounts/password_reset/", auth.PasswordResetView.as_view(), name="password_reset"),
    path("accounts/password_reset/done/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("accounts/reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("accounts/reset/done/", auth.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("register/", accounts.register, name="register"),
    path("activate/<int:pk>/<str:token>/", accounts.activate, name="activate"),
    path("users/", accounts.users, name="users"),
    path("users/<int:pk>/block/", accounts.block, name="block"),
    path("report/", views.report, name="report"),
    path("mailings/<int:pk>/send/", views.send, name="send"),
    path("mailings/<int:pk>/disable/", views.disable, name="disable"),
    path("<section:section>/", views.records, name="list"),
    path("<section:section>/new/", views.edit, name="new"),
    path("<section:section>/<int:pk>/", views.records, name="detail"),
    path("<section:section>/<int:pk>/edit/", views.edit, name="edit"),
    path("<section:section>/<int:pk>/delete/", views.delete, name="delete"),
]
