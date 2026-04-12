from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"payments", views.PaymentViewSet, basename="payment")

urlpatterns = [
    path("", include(router.urls)),
    # Вебхук Stripe
    path("webhook/", views.StripeWebhookView.as_view(), name="stripe-webhook"),
    # Информация о подписке
    path("subscription-info/", views.SubscriptionInfoView.as_view(), name="subscription-info"),
]
