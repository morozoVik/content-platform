import logging

import stripe
from django.conf import settings
from django.contrib.auth import get_user_model

from .models import Payment

# Настройка логирования
logger = logging.getLogger(__name__)

# Инициализируем Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY
User = get_user_model()


class StripeService:
    """Сервис для работы со Stripe"""

    @staticmethod
    def create_customer(user):
        """Создание клиента в Stripe"""
        try:
            customer = stripe.Customer.create(
                email=user.email if user.email else None,
                phone=user.phone_number,
                metadata={"user_id": user.id, "phone_number": user.phone_number},
            )

            # Сохраняем customer_id в профиль пользователя
            user.stripe_customer_id = customer.id
            user.save()

            logger.info(f"Stripe customer created for user {user.id}: {customer.id}")
            return customer
        except Exception as e:
            logger.error(f"Error creating Stripe customer for user {user.id}: {e}")
            return None

    @staticmethod
    def create_payment_intent(user, amount=None):
        """
        Создание PaymentIntent для оплаты
        """
        try:
            # Используем стандартную цену, если не указана
            if amount is None:
                amount = settings.SUBSCRIPTION_PRICE

            # Создаем или получаем customer
            if not user.stripe_customer_id:
                customer = StripeService.create_customer(user)
                if not customer:
                    logger.error(f"Failed to create customer for user {user.id}")
                    return None
                customer_id = customer.id
            else:
                customer_id = user.stripe_customer_id

            # Создаем PaymentIntent
            payment_intent = stripe.PaymentIntent.create(
                amount=amount,
                currency="rub",
                customer=customer_id,
                metadata={"user_id": user.id, "phone_number": user.phone_number, "purpose": "premium_subscription"},
                description=f"Премиум подписка для пользователя {user.phone_number}",
                automatic_payment_methods={
                    "enabled": True,
                },
            )

            # Создаем запись о платеже в нашей БД
            payment = Payment.objects.create(
                user=user,
                stripe_payment_intent_id=payment_intent.id,
                amount=amount / 100,  # Конвертируем в рубли
                status=Payment.Status.PENDING,
            )

            logger.info(f"Payment intent created: {payment_intent.id} for user {user.id}")
            return {
                "client_secret": payment_intent.client_secret,
                "payment_intent_id": payment_intent.id,
                "payment_id": payment.id,
            }

        except Exception as e:
            logger.error(f"Error creating payment intent for user {user.id}: {e}")
            return None

    @staticmethod
    def handle_webhook_event(event):
        """Обработка вебхук событий от Stripe"""
        try:
            event_type = event["type"]
            payment_intent = event["data"]["object"]
            payment_intent_id = payment_intent["id"]

            # Находим платеж в нашей БД
            try:
                payment = Payment.objects.get(stripe_payment_intent_id=payment_intent_id)
                logger.info(f"Processing webhook {event_type} for payment {payment_intent_id}")
            except Payment.DoesNotExist:
                logger.error(f"Payment not found for webhook: {payment_intent_id}")
                return False

            return StripeService.update_payment_status(payment, event_type)

        except Exception as e:
            logger.error(f"Error handling webhook: {e}")
            return False

    @staticmethod
    def update_payment_status(payment, status_event):
        """Обновление статуса платежа"""
        if status_event == "payment_intent.succeeded":
            payment.status = Payment.Status.SUCCEEDED
            payment.save()

            # Активируем премиум статус
            payment.mark_as_succeeded()
            logger.info(f"Payment succeeded: {payment.stripe_payment_intent_id}")
            return True

        elif status_event == "payment_intent.payment_failed":
            payment.status = Payment.Status.FAILED
            payment.save()
            logger.warning(f"Payment failed: {payment.stripe_payment_intent_id}")
            return True

        elif status_event == "payment_intent.canceled":
            payment.status = Payment.Status.CANCELED
            payment.save()
            logger.info(f"Payment canceled: {payment.stripe_payment_intent_id}")
            return True

        logger.warning(f"Unknown webhook event: {status_event}")
        return False
