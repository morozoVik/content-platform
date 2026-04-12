import json

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_protect
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import CustomUser


@csrf_protect
def login_view(request):
    """Вход в систему"""
    if request.user.is_authenticated:
        return redirect("/")

    # Обработка AJAX запроса
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        try:
            data = json.loads(request.body) if request.body else {}
            phone = data.get("phone_number", "").strip()
            password = data.get("password", "")
        except:
            return JsonResponse({"success": False, "error": "Ошибка формата данных"}, status=400)

        if not phone or not password:
            return JsonResponse({"success": False, "error": "Заполните все поля"}, status=400)

        user = authenticate(request, phone_number=phone, password=password)

        if user:
            login(request, user)
            refresh = RefreshToken.for_user(user)
            access_token = str(refresh.access_token)
            refresh_token = str(refresh)

            return JsonResponse(
                {"success": True, "access_token": access_token, "refresh_token": refresh_token, "redirect": "/"}
            )
        else:
            return JsonResponse({"success": False, "error": "Неверный номер или пароль"}, status=400)

    # Обработка обычного POST запроса
    if request.method == "POST":
        phone = request.POST.get("phone_number", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(request, phone_number=phone, password=password)

        if user:
            login(request, user)
            messages.success(request, f"Добро пожаловать!")
            return redirect("/")
        else:
            messages.error(request, "Неверный номер или пароль")

    return render(request, "auth/login.html")


@csrf_protect
def register_view(request):
    """Регистрация"""
    if request.user.is_authenticated:
        return redirect("/")

    # Обработка AJAX запроса
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        try:
            data = json.loads(request.body) if request.body else {}
            phone = data.get("phone_number", "").strip()
            password = data.get("password", "")
            password2 = data.get("password2", "")
        except:
            return JsonResponse({"success": False, "error": "Ошибка формата данных"}, status=400)

        errors = []
        if not phone or not password:
            errors.append("Заполните все поля")
        if password != password2:
            errors.append("Пароли не совпадают")
        if len(password) < 8:
            errors.append("Пароль должен быть минимум 8 символов")
        if CustomUser.objects.filter(phone_number=phone).exists():
            errors.append("Номер уже зарегистрирован")

        if errors:
            return JsonResponse({"success": False, "error": errors[0]}, status=400)

        user = CustomUser.objects.create_user(phone_number=phone, password=password)

        login(request, user)
        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        return JsonResponse(
            {"success": True, "access_token": access_token, "refresh_token": refresh_token, "redirect": "/"}
        )

    # Обработка обычного POST запроса
    if request.method == "POST":
        phone = request.POST.get("phone_number", "").strip()
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        errors = []
        if not phone or not password:
            errors.append("Заполните все поля")
        if password != password2:
            errors.append("Пароли не совпадают")
        if len(password) < 8:
            errors.append("Пароль должен быть минимум 8 символов")
        if CustomUser.objects.filter(phone_number=phone).exists():
            errors.append("Номер уже зарегистрирован")

        if errors:
            for error in errors:
                messages.error(request, error)
            return render(request, "auth/register.html")

        user = CustomUser.objects.create_user(phone_number=phone, password=password)

        login(request, user)
        messages.success(request, "Регистрация успешна!")
        return redirect("/")

    return render(request, "auth/register.html")


def logout_view(request):
    """Выход"""
    logout(request)
    messages.success(request, "Вы вышли из системы")
    return redirect("/")
