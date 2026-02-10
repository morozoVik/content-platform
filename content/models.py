from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


class Post(models.Model):
    """Модель для публикаций/постов"""
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='posts',
        verbose_name=_('author')
    )
    title = models.CharField(
        _('title'),
        max_length=200
    )
    content = models.TextField(
        _('content'),
        help_text=_('Main content of the post')
    )
    created_at = models.DateTimeField(
        _('created at'),
        auto_now_add=True
    )
    updated_at = models.DateTimeField(
        _('updated at'),
        auto_now=True
    )
    is_free = models.BooleanField(
        _('is free'),
        default=True,
        help_text=_('If checked, the post is available to all users')
    )
    price = models.DecimalField(
        _('price'),
        max_digits=10,
        decimal_places=2,
        default=0.00,
        help_text=_('Price for paid posts (in RUB)')
    )

    class Meta:
        verbose_name = _('post')
        verbose_name_plural = _('posts')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({'Free' if self.is_free else 'Paid'})"

    def can_view(self, user):
        """Проверяет, может ли пользователь просматривать пост"""
        if self.is_free:
            return True
        if user.is_authenticated and user.is_premium:
            return True
        return False