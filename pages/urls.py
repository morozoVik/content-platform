from django.urls import path

from . import views

urlpatterns = [
    # Главная
    path("", views.home_view, name="home"),
    # Аутентификация
    path("auth/login/", views.login_view, name="login"),
    path("auth/register/", views.register_view, name="register"),
    path("auth/logout/", views.logout_view, name="logout"),
    # Профиль
    path("profile/", views.profile_view, name="profile"),
    # Посты
    path("post/<int:post_id>/", views.post_detail_view, name="post_detail"),
    path("post/create/", views.post_create_view, name="post_create"),
    path("post/<int:post_id>/edit/", views.post_edit_view, name="post_edit"),
    path("post/<int:post_id>/delete/", views.post_delete_view, name="post_delete"),
    # Комментарии
    path("comment/<int:comment_id>/edit/", views.comment_edit_view, name="comment_edit"),
    path("comment/<int:comment_id>/delete/", views.comment_delete_view, name="comment_delete"),
    path("comment/<int:comment_id>/report/", views.comment_report_view, name="comment_report"),
    # Платежи
    path("payments/checkout/", views.checkout_view, name="checkout"),
]
