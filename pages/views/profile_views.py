from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from content.models import Post
from payments.models import Payment


@login_required
def profile_view(request):
    """Личный кабинет"""
    if request.method == "POST":
        action = request.POST.get("action", "")

        if action == "update_profile":
            return update_profile(request)
        elif action == "change_password":
            return change_password(request)

    user_posts = Post.objects.filter(author=request.user).order_by("-created_at")
    payments = Payment.objects.filter(user=request.user).order_by("-created_at")

    return render(
        request,
        "pages/profile.html",
        {
            "user_posts": user_posts,
            "user_posts_count": user_posts.count(),
            "payments": payments,
            "payments_count": payments.count(),
        },
    )


def update_profile(request):
    """Обновление профиля"""
    email = request.POST.get("email", "").strip()
    first_name = request.POST.get("first_name", "").strip()
    last_name = request.POST.get("last_name", "").strip()

    user = request.user
    user.email = email
    user.first_name = first_name
    user.last_name = last_name
    user.save()

    messages.success(request, "Профиль успешно обновлен!")
    return redirect("/profile/")


def change_password(request):
    """Смена пароля"""
    current = request.POST.get("current_password", "")
    new = request.POST.get("new_password", "")
    confirm = request.POST.get("confirm_password", "")

    user = request.user

    if not user.check_password(current):
        messages.error(request, "Текущий пароль неверен")
    elif new != confirm:
        messages.error(request, "Пароли не совпадают")
    elif len(new) < 8:
        messages.error(request, "Пароль должен быть минимум 8 символов")
    else:
        user.set_password(new)
        user.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Пароль успешно изменен!")

    return redirect("/profile/")
