import re

from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Сериализатор для регистрации пользователя"""

    password = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    tokens = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = CustomUser
        fields = ("phone_number", "password", "password2", "tokens")
        extra_kwargs = {"phone_number": {"required": True}}

    def get_tokens(self, obj):
        """Получение JWT токенов для пользователя"""
        refresh = RefreshToken.for_user(obj)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }

    def validate(self, attrs):
        """Проверка паролей"""
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password": "Password fields didn't match."})

        attrs.pop("password2")
        return attrs

    def validate_phone_number(self, value):
        """Валидация номера телефона"""
        # Проверяем формат: начинается с +, затем 10-15 цифр
        if not re.match(r"^\+\d{10,15}$", value):
            raise serializers.ValidationError("Phone number must be in format: +79123456789 (10-15 digits after +)")
        return value

    def create(self, validated_data):
        """Создание пользователя"""
        user = CustomUser.objects.create_user(
            phone_number=validated_data["phone_number"], password=validated_data["password"]
        )
        return user


class UserLoginSerializer(serializers.Serializer):
    """Сериализатор для входа пользователя"""

    phone_number = serializers.CharField(required=True)
    password = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    tokens = serializers.SerializerMethodField(read_only=True)

    def get_tokens(self, obj):
        """Получение JWT токенов для пользователя"""
        user = obj["user"]
        refresh = RefreshToken.for_user(user)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }

    def validate(self, attrs):
        """Валидация данных для входа"""
        phone_number = attrs.get("phone_number")
        password = attrs.get("password")

        if not phone_number or not password:
            raise serializers.ValidationError("Phone number and password are required")

        # Аутентификация пользователя
        user = authenticate(request=self.context.get("request"), phone_number=phone_number, password=password)

        if not user:
            raise serializers.ValidationError("Invalid phone number or password")

        if not user.is_active:
            raise serializers.ValidationError("User account is disabled")

        # Возвращаем данные пользователя и токены
        attrs["user"] = user
        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    """Сериализатор для профиля пользователя"""

    class Meta:
        model = CustomUser
        fields = ("id", "phone_number", "email", "first_name", "last_name", "is_premium", "date_joined")
        read_only_fields = ("id", "phone_number", "is_premium", "date_joined")
