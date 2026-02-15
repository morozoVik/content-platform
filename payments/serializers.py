from rest_framework import serializers

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    """Сериализатор для платежей"""

    user_info = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ["id", "user", "user_info", "stripe_payment_intent_id", "amount", "status", "created_at", "updated_at"]
        read_only_fields = ["user", "stripe_payment_intent_id", "status"]

    def get_user_info(self, obj):
        """Информация о пользователе"""
        return {"id": obj.user.id, "phone_number": obj.user.phone_number, "is_premium": obj.user.is_premium}


class CreatePaymentSerializer(serializers.Serializer):
    """Сериализатор для создания платежа"""

    amount = serializers.IntegerField(
        required=False,
        min_value=100,  # Минимум 1 рубль
        max_value=1000000,  # Максимум 10,000 рублей
        help_text="Сумма в копейках (опционально, по умолчанию 29900)",
    )

    def validate_amount(self, value):
        """Валидация суммы"""
        if value and value < 100:
            raise serializers.ValidationError("Минимальная сумма - 100 копеек (1 рубль)")
        return value


class PaymentWebhookSerializer(serializers.Serializer):
    """Сериализатор для вебхука Stripe"""

    id = serializers.CharField()
    object = serializers.CharField()
    api_version = serializers.CharField(required=False)
    created = serializers.IntegerField(required=False)
    data = serializers.DictField()
    livemode = serializers.BooleanField(required=False)
    pending_webhooks = serializers.IntegerField(required=False)
    request = serializers.DictField(required=False)
    type = serializers.CharField()
