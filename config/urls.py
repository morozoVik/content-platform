from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

handler404 = "pages.views.custom_404_view"
handler500 = "pages.views.custom_500_view"

urlpatterns = [
    # Админка
    path("admin/", admin.site.urls),
    # API endpoints
    path("api/auth/", include("users.urls")),
    path("api/content/", include("content.urls")),
    path("api/payments/", include("payments.urls")),
    # Основные страницы (фронтенд)
    path("", include("pages.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
