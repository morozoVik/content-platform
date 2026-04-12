from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Post(models.Model):
    """Модель для публикаций/постов"""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts", verbose_name=_("author")
    )
    title = models.CharField(_("title"), max_length=200)
    content = models.TextField(_("content"), help_text=_("Main content of the post"))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    is_free = models.BooleanField(
        _("is free"), default=True, help_text=_("If checked, the post is available to all users")
    )
    price = models.DecimalField(
        _("price"), max_digits=10, decimal_places=2, default=0.00, help_text=_("Price for paid posts (in RUB)")
    )
    views = models.PositiveIntegerField(_("views"), default=0, help_text=_("Number of post views"))

    class Meta:
        verbose_name = _("post")
        verbose_name_plural = _("posts")
        ordering = ["-created_at"]

    def __str__(self):
        """Строковое представление поста"""
        status = "Free" if self.is_free else "Paid"
        return f"{self.title} ({status})"

    def can_view(self, user):
        """Проверяет, может ли пользователь просматривать пост"""
        # Бесплатный пост доступен всем
        if self.is_free:
            return True

        # Проверяем, что пользователь существует (не анонимный)
        if user and user.is_authenticated:
            # Автор всегда может смотреть свой пост
            if user == self.author:
                return True
            # Премиум пользователи могут смотреть платный контент
            if user.is_premium:
                return True

        return False


class Comment(models.Model):
    """Модель для комментариев к постам"""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments", verbose_name=_("post"))
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments", verbose_name=_("author")
    )
    content = models.TextField(_("content"), max_length=1000, help_text=_("Comment text (max 1000 characters)"))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("comment")
        verbose_name_plural = _("comments")
        ordering = ["-created_at"]

    def __str__(self):
        return f"Comment by {self.author.phone_number} on {self.post.title}"


class CommentReport(models.Model):
    """Модель для жалоб на комментарии"""

    REASON_CHOICES = [
        ("spam", "Спам"),
        ("offensive", "Оскорбление"),
        ("inappropriate", "Неприемлемый контент"),
        ("other", "Другое"),
    ]

    comment = models.ForeignKey("Comment", on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comment_reports")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, default="other")
    created_at = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="resolved_reports"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Жалоба на комментарий"
        verbose_name_plural = "Жалобы на комментарии"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Жалоба #{self.id} на коммент {self.comment.id}"
