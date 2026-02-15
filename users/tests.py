from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class CustomUserModelTests(TestCase):
    """Тесты для модели CustomUser"""

    def setUp(self):
        self.user_data = {"phone_number": "+79123456789", "password": "testpass123"}

    def test_create_user(self):
        """Тест создания обычного пользователя"""
        user = User.objects.create_user(**self.user_data)

        self.assertEqual(user.phone_number, "+79123456789")
        self.assertTrue(user.check_password("testpass123"))
        self.assertFalse(user.is_premium)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertIsNone(user.stripe_customer_id)
        self.assertEqual(str(user), "+79123456789")

    def test_create_user_without_phone(self):
        """Тест создания пользователя без номера телефона"""
        with self.assertRaises(ValueError) as context:
            User.objects.create_user(phone_number="", password="test123")
        self.assertTrue("Phone number must be set" in str(context.exception))

    def test_create_superuser(self):
        """Тест создания суперпользователя"""
        superuser = User.objects.create_superuser(phone_number="+79998887766", password="admin123")

        self.assertEqual(superuser.phone_number, "+79998887766")
        self.assertTrue(superuser.is_staff)
        self.assertTrue(superuser.is_superuser)
        self.assertTrue(superuser.is_active)

    def test_user_str_method(self):
        """Тест строкового представления"""
        user = User.objects.create_user(**self.user_data)
        self.assertEqual(str(user), "+79123456789")

    def test_premium_status(self):
        """Тест премиум статуса"""
        user = User.objects.create_user(**self.user_data)
        self.assertFalse(user.is_premium)

        user.is_premium = True
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_premium)

    def test_stripe_customer_id(self):
        """Тест Stripe customer ID"""
        user = User.objects.create_user(**self.user_data)
        self.assertIsNone(user.stripe_customer_id)

        user.stripe_customer_id = "cus_test123456"
        user.save()
        user.refresh_from_db()
        self.assertEqual(user.stripe_customer_id, "cus_test123456")


class UserAPITests(APITestCase):
    """Тесты для API аутентификации"""

    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse("user-register")
        self.login_url = reverse("user-login")
        self.profile_url = reverse("user-profile")
        self.token_refresh_url = reverse("token-refresh")

        self.valid_user_data = {"phone_number": "+79123456789", "password": "TestPass123!", "password2": "TestPass123!"}

        self.user = User.objects.create_user(phone_number="+79998887766", password="existing123")

    def test_user_registration_success(self):
        """Успешная регистрация пользователя"""
        response = self.client.post(self.register_url, self.valid_user_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["phone_number"], "+79123456789")
        self.assertIn("tokens", response.data)
        self.assertIn("access", response.data["tokens"])
        self.assertIn("refresh", response.data["tokens"])

        # Проверяем, что пользователь действительно создан
        user = User.objects.get(phone_number="+79123456789")
        self.assertIsNotNone(user)
        self.assertFalse(user.is_premium)

    def test_user_registration_password_mismatch(self):
        """Ошибка: пароли не совпадают"""
        data = self.valid_user_data.copy()
        data["password2"] = "WrongPassword123"

        response = self.client.post(self.register_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)

    def test_user_registration_duplicate_phone(self):
        """Ошибка: номер телефона уже существует"""
        # Создаем пользователя с таким же номером
        User.objects.create_user(phone_number="+79123456789", password="somepass123")

        response = self.client.post(self.register_url, self.valid_user_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone_number", response.data)

    def test_user_registration_invalid_phone(self):
        """Ошибка: невалидный номер телефона"""
        data = self.valid_user_data.copy()
        data["phone_number"] = "invalid_phone"

        response = self.client.post(self.register_url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_registration_missing_fields(self):
        """Ошибка: отсутствуют обязательные поля"""
        response = self.client.post(self.register_url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone_number", response.data)
        self.assertIn("password", response.data)
        self.assertIn("password2", response.data)

    def test_user_login_success(self):
        """Успешный вход в систему"""
        # Сначала создаем пользователя
        self.client.post(self.register_url, self.valid_user_data, format="json")

        # Пытаемся войти
        login_data = {
            "phone_number": self.valid_user_data["phone_number"],
            "password": self.valid_user_data["password"],
        }
        response = self.client.post(self.login_url, login_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("tokens", response.data)
        self.assertIn("access", response.data["tokens"])
        self.assertIn("refresh", response.data["tokens"])
        self.assertEqual(response.data["user"]["phone_number"], self.valid_user_data["phone_number"])

    def test_user_login_wrong_password(self):
        """Ошибка: неверный пароль"""
        # Создаем пользователя
        self.client.post(self.register_url, self.valid_user_data, format="json")

        # Пытаемся войти с неверным паролем
        login_data = {"phone_number": self.valid_user_data["phone_number"], "password": "wrongpassword"}
        response = self.client.post(self.login_url, login_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("non_field_errors", response.data)

    def test_user_login_nonexistent_user(self):
        """Ошибка: пользователь не существует"""
        login_data = {"phone_number": "+79999999999", "password": "somepass123"}
        response = self.client.post(self.login_url, login_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_login_missing_credentials(self):
        """Ошибка: отсутствуют учетные данные"""
        response = self.client.post(self.login_url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_profile_authenticated(self):
        """Получение профиля авторизованным пользователем"""
        # Регистрируем и получаем токен
        register_response = self.client.post(self.register_url, self.valid_user_data, format="json")
        access_token = register_response.data["tokens"]["access"]

        # Запрашиваем профиль
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["phone_number"], self.valid_user_data["phone_number"])
        self.assertIn("id", response.data)
        self.assertIn("is_premium", response.data)

    def test_get_profile_unauthenticated(self):
        """Ошибка: получение профиля без авторизации"""
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_profile_authenticated(self):
        """Обновление профиля авторизованным пользователем"""
        # Регистрируем и получаем токен
        register_response = self.client.post(self.register_url, self.valid_user_data, format="json")
        access_token = register_response.data["tokens"]["access"]

        # Обновляем профиль
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        update_data = {"first_name": "Иван", "last_name": "Иванов", "email": "ivan@example.com"}
        response = self.client.patch(self.profile_url, update_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["first_name"], "Иван")
        self.assertEqual(response.data["last_name"], "Иванов")
        self.assertEqual(response.data["email"], "ivan@example.com")

    def test_token_refresh_success(self):
        """Успешное обновление access токена"""
        # Регистрируем и получаем refresh токен
        register_response = self.client.post(self.register_url, self.valid_user_data, format="json")
        refresh_token = register_response.data["tokens"]["refresh"]

        # Обновляем токен
        response = self.client.post(self.token_refresh_url, {"refresh": refresh_token}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_token_refresh_invalid(self):
        """Ошибка: невалидный refresh токен"""
        response = self.client.post(self.token_refresh_url, {"refresh": "invalid_token"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_phone_number_validation(self):
        """Валидация номера телефона"""
        invalid_phones = [
            "abc123",  # буквы
            "12345",  # слишком короткий
            "+7(123)4567890",  # скобки
            "+7-123-456-7890",  # дефисы
        ]

        for phone in invalid_phones:
            data = self.valid_user_data.copy()
            data["phone_number"] = phone

            response = self.client.post(self.register_url, data, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
