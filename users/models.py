from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUserManager(BaseUserManager):
    """Кастомный менеджер для модели User с использованием phone_number вместо username"""

    def create_user(self, phone_number, password=None, **extra_fields):
        """Создает и возвращает пользователя с phone_number"""
        if not phone_number:
            raise ValueError(_('Phone number must be set'))
        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        """Создает и возвращает суперпользователя"""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError(_('Superuser must have is_staff=True'))
        if extra_fields.get('is_superuser') is not True:
            raise ValueError(_('Superuser must have is_superuser=True'))

        return self.create_user(phone_number, password, **extra_fields)


class CustomUser(AbstractUser):
    """Кастомная модель пользователя с phone_number вместо username"""
    username = None  # Убираем стандартное поле username
    phone_number = models.CharField(
        _('phone number'),
        max_length=15,
        unique=True,
        help_text=_('Required. 15 characters or fewer. Digits only.')
    )
    is_premium = models.BooleanField(
        _('premium status'),
        default=False,
        help_text=_('Designates whether the user has paid for premium access.')
    )
    stripe_customer_id = models.CharField(
        _('Stripe Customer ID'),
        max_length=255,
        blank=True,
        null=True,
        help_text=_('Stripe customer ID for payment processing')
    )

    USERNAME_FIELD = 'phone_number'  # Используем phone_number для аутентификации
    REQUIRED_FIELDS = []  # Убираем email из обязательных полей

    objects = CustomUserManager()

    class Meta:
        verbose_name = _('user')
        verbose_name_plural = _('users')

    def __str__(self):
        return self.phone_number