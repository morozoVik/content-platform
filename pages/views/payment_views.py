from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def checkout_view(request):
    """Страница оплаты"""
    price = settings.SUBSCRIPTION_PRICE / 100
    price_in_kopecks = settings.SUBSCRIPTION_PRICE

    return render(
        request,
        "payments/checkout.html",
        {
            "price": price,
            "price_in_kopecks": price_in_kopecks,
            "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
        },
    )
