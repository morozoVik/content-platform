from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import Payment
from .services import StripeService

User = get_user_model()


class PaymentModelTests(TestCase):
    """Тесты для модели Payment"""

    def setUp(self):
        self.user = User.objects.create_user(phone_number="+79123456789", password="testpass123")

        self.payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_123456", amount=299.00, status=Payment.Status.PENDING
        )

    def test_create_payment(self):
        """Тест создания платежа"""
        self.assertEqual(self.payment.user, self.user)
        self.assertEqual(self.payment.amount, 299.00)
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.payment.stripe_payment_intent_id, "pi_test_123456")
        self.assertEqual(str(self.payment), f"Payment {self.payment.id} - {self.user.phone_number} - 299.00 RUB")

    def test_mark_as_succeeded(self):
        """Тест отметки платежа как успешного"""
        self.assertFalse(self.user.is_premium)

        self.payment.mark_as_succeeded()
        self.payment.refresh_from_db()
        self.user.refresh_from_db()

        self.assertEqual(self.payment.status, Payment.Status.SUCCEEDED)
        self.assertTrue(self.user.is_premium)

    def test_payment_status_choices(self):
        """Тест выбора статусов платежа"""
        self.payment.status = Payment.Status.SUCCEEDED
        self.payment.save()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "succeeded")

        self.payment.status = Payment.Status.FAILED
        self.payment.save()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "failed")

        self.payment.status = Payment.Status.CANCELED
        self.payment.save()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "canceled")

    def test_payment_ordering(self):
        """Тест сортировки платежей"""
        Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_789", amount=500.00, status=Payment.Status.PENDING
        )

        payments = Payment.objects.all()
        self.assertEqual(payments.count(), 2)

        # Проверяем сортировку по убыванию created_at
        for i in range(len(payments) - 1):
            self.assertGreaterEqual(payments[i].created_at, payments[i + 1].created_at)


class PaymentAPITests(APITestCase):
    """Тесты для API платежей"""

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(phone_number="+79123456789", password="testpass123")

        self.premium_user = User.objects.create_user(phone_number="+79998887777", password="premium123")
        self.premium_user.is_premium = True
        self.premium_user.save()

        # 👇 ДОБАВЬТЕ ЭТУ СТРОКУ - создаем обычного пользователя
        self.regular_user = User.objects.create_user(phone_number="+79998887766", password="regular123")

        self.payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_123456", amount=299.00, status=Payment.Status.PENDING
        )

        self.payment_list_url = reverse("payment-list")
        self.payment_detail_url = reverse("payment-detail", kwargs={"pk": self.payment.pk})
        self.create_payment_intent_url = reverse("payment-create-payment-intent")
        self.subscription_info_url = reverse("subscription-info")

    def get_token(self, user):
        """Получение JWT токена"""
        response = self.client.post(
            reverse("user-login"),
            {"phone_number": user.phone_number, "password": "testpass123" if user == self.user else "premium123"},
            format="json",
        )
        return response.data["tokens"]["access"]

    @patch("payments.services.stripe.PaymentIntent.create")
    @patch("payments.services.stripe.Customer.create")
    def test_create_payment_intent_success(self, mock_customer_create, mock_payment_intent_create):
        """Успешное создание PaymentIntent"""
        # Настройка моков
        mock_customer = MagicMock()
        mock_customer.id = "cus_test123"
        mock_customer_create.return_value = mock_customer

        mock_payment_intent = MagicMock()
        mock_payment_intent.id = "pi_test_new"
        mock_payment_intent.client_secret = "pi_test_new_secret_123"
        mock_payment_intent_create.return_value = mock_payment_intent

        # Авторизация
        token = self.get_token(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # Запрос
        response = self.client.post(self.create_payment_intent_url, {"amount": 29900}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertIn("client_secret", response.data)
        self.assertIn("payment_intent_id", response.data)
        self.assertIn("payment_id", response.data)

        # Проверяем, что платеж создан в БД
        payment = Payment.objects.filter(stripe_payment_intent_id="pi_test_new").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.user, self.user)
        self.assertEqual(payment.amount, 299.00)
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_create_payment_intent_unauthenticated(self):
        """Ошибка: создание PaymentIntent без авторизации"""
        response = self.client.post(self.create_payment_intent_url, {"amount": 29900}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_payment_intent_invalid_amount(self):
        """Ошибка: невалидная сумма"""
        token = self.get_token(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # Сумма меньше 100 копеек
        response = self.client.post(self.create_payment_intent_url, {"amount": 50}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Сумма больше 1,000,000 копеек
        response = self.client.post(self.create_payment_intent_url, {"amount": 1000001}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_payment_list_authenticated(self):
        """Авторизованный пользователь видит свои платежи"""
        token = self.get_token(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.payment_list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            payments = response.data["results"]
        else:
            payments = response.data

        self.assertEqual(len(payments), 1)  # У пользователя 1 платеж
        self.assertEqual(payments[0]["id"], self.payment.id)

    def test_payment_list_other_user(self):
        """Пользователь не видит чужие платежи"""
        # Создаем платеж для другого пользователя
        Payment.objects.create(
            user=self.regular_user,  # Создаем платеж для обычного пользователя
            stripe_payment_intent_id="pi_test_other",
            amount=299.00,
            status=Payment.Status.PENDING,
        )

        token = self.get_token(self.premium_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.payment_list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            payments = response.data["results"]
        else:
            payments = response.data

        # Премиум пользователь не должен видеть платежи обычного пользователя
        self.assertEqual(len(payments), 0)

    def test_payment_list_unauthenticated(self):
        """Ошибка: список платежей без авторизации"""
        response = self.client.get(self.payment_list_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ----- Тесты информации о подписке -----
    def test_subscription_info_authenticated(self):
        """Получение информации о подписке"""
        token = self.get_token(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.subscription_info_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["phone_number"], self.user.phone_number)
        self.assertEqual(response.data["user"]["is_premium"], self.user.is_premium)
        self.assertIn("subscription", response.data)
        self.assertIn("price", response.data["subscription"])
        self.assertIn("stripe", response.data)

    def test_subscription_info_unauthenticated(self):
        """Ошибка: информация о подписке без авторизации"""
        response = self.client.get(self.subscription_info_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_subscription_info_premium_user(self):
        """Информация о подписке для премиум пользователя"""
        token = self.get_token(self.premium_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.subscription_info_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["user"]["is_premium"])


class StripeServiceTests(TestCase):
    """Тесты для StripeService"""

    def setUp(self):
        self.user = User.objects.create_user(phone_number="+79123456789", password="testpass123")

    @patch("payments.services.stripe.Customer.create")
    def test_create_customer_success(self, mock_customer_create):
        """Успешное создание клиента в Stripe"""
        mock_customer = MagicMock()
        mock_customer.id = "cus_test_123"
        mock_customer_create.return_value = mock_customer

        customer = StripeService.create_customer(self.user)

        self.assertEqual(customer.id, "cus_test_123")
        self.user.refresh_from_db()
        self.assertEqual(self.user.stripe_customer_id, "cus_test_123")
        mock_customer_create.assert_called_once()

    @patch("payments.services.stripe.Customer.create")
    def test_create_customer_error(self, mock_customer_create):
        """Ошибка при создании клиента"""
        mock_customer_create.side_effect = Exception("Stripe error")

        customer = StripeService.create_customer(self.user)

        self.assertIsNone(customer)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.stripe_customer_id)

    @patch("payments.services.stripe.PaymentIntent.create")
    @patch("payments.services.stripe.Customer.create")
    def test_create_payment_intent_success(self, mock_customer_create, mock_payment_intent_create):
        """Успешное создание PaymentIntent"""
        mock_customer = MagicMock()
        mock_customer.id = "cus_test_123"
        mock_customer_create.return_value = mock_customer

        mock_payment_intent = MagicMock()
        mock_payment_intent.id = "pi_test_123"
        mock_payment_intent.client_secret = "pi_secret_123"
        mock_payment_intent_create.return_value = mock_payment_intent

        result = StripeService.create_payment_intent(self.user, amount=29900)

        self.assertIsNotNone(result)
        self.assertEqual(result["payment_intent_id"], "pi_test_123")
        self.assertEqual(result["client_secret"], "pi_secret_123")

        # Проверяем, что платеж создан в БД
        payment = Payment.objects.filter(stripe_payment_intent_id="pi_test_123").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.user, self.user)
        self.assertEqual(payment.amount, 299.00)
        self.assertEqual(payment.status, Payment.Status.PENDING)

    @patch("payments.services.stripe.PaymentIntent.create")
    def test_create_payment_intent_with_existing_customer(self, mock_payment_intent_create):
        """Создание PaymentIntent с существующим customer_id"""
        self.user.stripe_customer_id = "cus_existing_123"
        self.user.save()

        mock_payment_intent = MagicMock()
        mock_payment_intent.id = "pi_test_123"
        mock_payment_intent.client_secret = "pi_secret_123"
        mock_payment_intent_create.return_value = mock_payment_intent

        result = StripeService.create_payment_intent(self.user)

        self.assertIsNotNone(result)
        self.assertEqual(result["payment_intent_id"], "pi_test_123")

        # Проверяем, что был использован существующий customer
        call_kwargs = mock_payment_intent_create.call_args.kwargs
        self.assertEqual(call_kwargs["customer"], "cus_existing_123")

    def test_handle_webhook_payment_succeeded(self):
        """Обработка вебхука успешного платежа"""
        payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_success", amount=299.00, status=Payment.Status.PENDING
        )

        # Создаем тестовое событие
        event = {"type": "payment_intent.succeeded", "data": {"object": {"id": "pi_test_success"}}}

        result = StripeService.handle_webhook_event(event)

        self.assertTrue(result)

        # Проверяем, что платеж отмечен как успешный
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)

        # Проверяем, что пользователь стал премиум
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_premium)

    def test_handle_webhook_payment_failed(self):
        """Обработка вебхука неуспешного платежа"""
        payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_failed", amount=299.00, status=Payment.Status.PENDING
        )

        event = {"type": "payment_intent.payment_failed", "data": {"object": {"id": "pi_test_failed"}}}

        result = StripeService.handle_webhook_event(event)

        self.assertTrue(result)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)

        # Пользователь не становится премиум
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_premium)

    def test_handle_webhook_payment_canceled(self):
        """Обработка вебхука отмены платежа"""
        payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_canceled", amount=299.00, status=Payment.Status.PENDING
        )

        event = {"type": "payment_intent.canceled", "data": {"object": {"id": "pi_test_canceled"}}}

        result = StripeService.handle_webhook_event(event)

        self.assertTrue(result)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CANCELED)

    def test_handle_webhook_payment_not_found(self):
        """Обработка вебхука для несуществующего платежа"""
        event = {"type": "payment_intent.succeeded", "data": {"object": {"id": "pi_non_existent"}}}

        result = StripeService.handle_webhook_event(event)

        self.assertFalse(result)
