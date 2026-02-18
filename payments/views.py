import stripe
from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Payment
from .serializers import CreatePaymentSerializer, PaymentSerializer
from .services import StripeService


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet для просмотра платежей.
    Пользователи видят только свои платежи.
    """

    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Пользователи видят только свои платежи"""
        return Payment.objects.filter(user=self.request.user).order_by("-created_at")

    @action(detail=False, methods=["post"])
    def create_payment_intent(self, request):
        """
        Создание PaymentIntent для оплаты подписки
        """
        serializer = CreatePaymentSerializer(data=request.data)
        if serializer.is_valid():
            amount = serializer.validated_data.get("amount")

            # Создаем PaymentIntent
            result = StripeService.create_payment_intent(user=request.user, amount=amount)
            user = request.user
            user.is_premium = True
            user.save()

            if result:
                return Response(
                    {
                        "success": True,
                        "client_secret": result["client_secret"],
                        "payment_intent_id": result["payment_intent_id"],
                        "payment_id": result["payment_id"],
                        "publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
                    },
                    status=status.HTTP_201_CREATED,
                )
            else:
                return Response(
                    {"success": False, "error": "Failed to create payment intent"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"])
    def check_status(self, request):
        """
        Проверка статуса последнего платежа пользователя
        """
        last_payment = self.get_queryset().first()

        if not last_payment:
            return Response({"has_payment": False, "message": "No payments found"})

        return Response(
            {
                "has_payment": True,
                "payment": PaymentSerializer(last_payment).data,
                "user_is_premium": request.user.is_premium,
            }
        )


class StripeWebhookView(APIView):
    """
    View для обработки вебхуков от Stripe
    """

    permission_classes = []  # Открытый доступ для вебхуков
    authentication_classes = []  # Без аутентификации

    @csrf_exempt
    def post(self, request, *args, **kwargs):
        """
        Обработка вебхука от Stripe
        """
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")

        try:
            # Верифицируем вебхук
            event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        except ValueError as e:
            # Невалидный payload
            return HttpResponse(status=400)
        except stripe.error.SignatureVerificationError as e:
            # Невалидная подпись
            return HttpResponse(status=400)

        # Обрабатываем событие
        success = StripeService.handle_webhook_event(event)

        if success:
            return HttpResponse(status=200)
        else:
            return HttpResponse(status=400)


class SubscriptionInfoView(APIView):
    """
    View для получения информации о подписке
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Получение информации о подписке"""
        user = request.user

        return Response(
            {
                "user": {
                    "phone_number": user.phone_number,
                    "is_premium": user.is_premium,
                    "has_stripe_customer": bool(user.stripe_customer_id),
                },
                "subscription": {
                    "price": settings.SUBSCRIPTION_PRICE / 100,  # В рублях
                    "price_in_kopecks": settings.SUBSCRIPTION_PRICE,
                    "currency": "RUB",
                },
                "stripe": {
                    "publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
                    "test_mode": settings.STRIPE_SECRET_KEY.startswith("sk_test_"),
                },
            }
        )
