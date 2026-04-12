from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from content.models import Comment, Post
from payments.models import Payment

User = get_user_model()


class PagesViewsTests(TestCase):
    """Тесты для views фронтенда"""

    def setUp(self):
        self.client = Client()

        # Создаем пользователей
        self.user = User.objects.create_user(
            phone_number="+79123456789",
            password="testpass123",
            first_name="Иван",
            last_name="Иванов",
            email="ivan@example.com",
        )

        self.other_user = User.objects.create_user(phone_number="+79998887766", password="testpass123")

        self.premium_user = User.objects.create_user(
            phone_number="+79998887777", password="testpass123", is_premium=True
        )

        # Создаем посты
        self.free_post = Post.objects.create(
            author=self.user, title="Бесплатный пост", content="Бесплатное содержание", is_free=True, price=0
        )

        self.paid_post = Post.objects.create(
            author=self.user, title="Платный пост", content="Платное содержание", is_free=False, price=999.99
        )

        # Создаем комментарий
        self.comment = Comment.objects.create(post=self.free_post, author=self.user, content="Тестовый комментарий")

        # Создаем платеж
        self.payment = Payment.objects.create(
            user=self.user, stripe_payment_intent_id="pi_test_123", amount=299.00, status="succeeded"
        )

    # Тесты аутентификации
    def test_login_view_get(self):
        """GET запрос на страницу входа"""
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/login.html")

    def test_login_view_post_success(self):
        """Успешный вход"""
        response = self.client.post(reverse("login"), {"phone_number": "+79123456789", "password": "testpass123"})
        self.assertRedirects(response, "/")

    def test_login_view_post_invalid(self):
        """Неверные данные для входа"""
        response = self.client.post(reverse("login"), {"phone_number": "+79123456789", "password": "wrongpassword"})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/login.html")

    def test_register_view_get(self):
        """GET запрос на страницу регистрации"""
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/register.html")

    def test_register_view_post_success(self):
        """Успешная регистрация"""
        response = self.client.post(
            reverse("register"), {"phone_number": "+79991112233", "password": "newpass123", "password2": "newpass123"}
        )
        self.assertRedirects(response, "/")
        self.assertTrue(User.objects.filter(phone_number="+79991112233").exists())

    def test_register_view_post_password_mismatch(self):
        """Ошибка: пароли не совпадают"""
        response = self.client.post(
            reverse("register"), {"phone_number": "+79991112233", "password": "pass123", "password2": "pass456"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/register.html")

    def test_logout_view(self):
        """Выход из системы"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.get(reverse("logout"))
        self.assertRedirects(response, "/")

    # Тесты постов
    def test_home_view_anonymous(self):
        """Главная страница для анонимного пользователя"""
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "pages/home.html")
        self.assertContains(response, "Бесплатный пост")
        self.assertNotContains(response, "Платный пост")

    def test_home_view_premium_user(self):
        """Главная страница для премиум пользователя"""
        self.client.login(phone_number="+79998887777", password="testpass123")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Бесплатный пост")
        self.assertContains(response, "Платный пост")

    def test_home_view_filter_free(self):
        """Фильтр бесплатных постов"""
        response = self.client.get(reverse("home") + "?filter=free")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Бесплатный пост")
        self.assertNotContains(response, "Платный пост")

    def test_post_detail_view_free_anonymous(self):
        """Детальный просмотр бесплатного поста анонимом"""
        response = self.client.get(reverse("post_detail", args=[self.free_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "pages/post_detail.html")
        self.assertContains(response, "Бесплатный пост")

    def test_post_detail_view_paid_anonymous(self):
        """Детальный просмотр платного поста анонимом"""
        response = self.client.get(reverse("post_detail", args=[self.paid_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Это премиум контент")

    def test_post_detail_view_paid_premium(self):
        """Детальный просмотр платного поста премиум пользователем"""
        self.client.login(phone_number="+79998887777", password="testpass123")
        response = self.client.get(reverse("post_detail", args=[self.paid_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Платный пост")
        self.assertContains(response, "Платное содержание")

    def test_post_create_view_get(self):
        """GET запрос на создание поста"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.get(reverse("post_create"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "pages/post_form.html")

    def test_post_create_view_post(self):
        """Создание нового поста"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("post_create"), {"title": "Новый пост", "content": "Содержание", "is_free": "on", "price": "0"}
        )
        self.assertEqual(response.status_code, 302)  # Redirect
        self.assertTrue(Post.objects.filter(title="Новый пост").exists())

    def test_post_edit_view_get(self):
        """GET запрос на редактирование поста"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.get(reverse("post_edit", args=[self.free_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "pages/post_form.html")

    def test_post_edit_view_post(self):
        """Редактирование поста"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("post_edit", args=[self.free_post.id]),
            {"title": "Обновленный заголовок", "content": "Обновленное содержание", "is_free": "on", "price": "0"},
        )
        self.assertEqual(response.status_code, 302)
        self.free_post.refresh_from_db()
        self.assertEqual(self.free_post.title, "Обновленный заголовок")

    def test_post_edit_view_not_author(self):
        """Попытка редактирования не своим постом"""
        self.client.login(phone_number="+79998887766", password="testpass123")
        response = self.client.get(reverse("post_edit", args=[self.free_post.id]))
        self.assertRedirects(response, reverse("post_detail", args=[self.free_post.id]))

    def test_post_delete_view(self):
        """Удаление поста"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(reverse("post_delete", args=[self.free_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"success": True})
        self.assertFalse(Post.objects.filter(id=self.free_post.id).exists())

    def test_post_delete_view_not_author(self):
        """Попытка удаления не своего поста"""
        self.client.login(phone_number="+79998887766", password="testpass123")
        response = self.client.post(reverse("post_delete", args=[self.free_post.id]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Post.objects.filter(id=self.free_post.id).exists())

    # Тесты комментариев
    def test_create_comment_ajax(self):
        """Создание комментария через AJAX"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("post_detail", args=[self.free_post.id]),
            {"content": "Новый комментарий"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("id", data)
        self.assertEqual(data["content"], "Новый комментарий")

    def test_create_comment_empty(self):
        """Создание пустого комментария"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("post_detail", args=[self.free_post.id]),
            {"content": ""},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_edit_comment(self):
        """Редактирование комментария"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("comment_edit", args=[self.comment.id]),
            {"content": "Обновленный комментарий"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.content, "Обновленный комментарий")

    def test_edit_comment_not_author(self):
        """Редактирование чужого комментария"""
        self.client.login(phone_number="+79998887766", password="testpass123")
        response = self.client.post(
            reverse("comment_edit", args=[self.comment.id]),
            {"content": "Попытка взлома"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_delete_comment(self):
        """Удаление комментария"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(reverse("comment_delete", args=[self.comment.id]))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertFalse(Comment.objects.filter(id=self.comment.id).exists())

    def test_delete_comment_not_author(self):
        """Удаление чужого комментария"""
        self.client.login(phone_number="+79998887766", password="testpass123")
        response = self.client.post(reverse("comment_delete", args=[self.comment.id]))
        self.assertEqual(response.status_code, 403)

    # Тесты профиля
    def test_profile_view_authenticated(self):
        """Просмотр профиля авторизованным пользователем"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "pages/profile.html")
        self.assertContains(response, "Иван Иванов")
        self.assertContains(response, "ivan@example.com")

    def test_profile_view_unauthenticated(self):
        """Просмотр профиля без авторизации"""
        response = self.client.get(reverse("profile"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('profile')}")

    def test_profile_update(self):
        """Обновление профиля"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("profile"),
            {"action": "update_profile", "email": "newemail@example.com", "first_name": "Петр", "last_name": "Петров"},
        )
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "newemail@example.com")
        self.assertEqual(self.user.first_name, "Петр")
        self.assertEqual(self.user.last_name, "Петров")

    def test_change_password_success(self):
        """Успешная смена пароля"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("profile"),
            {
                "action": "change_password",
                "current_password": "testpass123",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpassword123"))

    def test_change_password_wrong_current(self):
        """Смена пароля с неверным текущим"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.post(
            reverse("profile"),
            {
                "action": "change_password",
                "current_password": "wrongpass",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("testpass123"))

    # Тесты платежей
    def test_checkout_view_authenticated(self):
        """Страница оплаты для авторизованного пользователя"""
        self.client.login(phone_number="+79123456789", password="testpass123")
        response = self.client.get(reverse("checkout"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "payments/checkout.html")

    def test_checkout_view_unauthenticated(self):
        """Страница оплаты без авторизации"""
        response = self.client.get(reverse("checkout"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('checkout')}")

    # Тесты ошибок
    def test_404_page(self):
        """Страница 404"""
        response = self.client.get("/non-existent-page/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
