from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from .models import Post
from .permissions import CanViewPaidContent, IsAuthorOrReadOnly

User = get_user_model()


class PostModelTests(TestCase):
    """Тесты для модели Post"""

    def setUp(self):
        self.user = User.objects.create_user(phone_number="+79123456789", password="testpass123")

        self.free_post = Post.objects.create(
            author=self.user, title="Бесплатный пост", content="Бесплатное содержание", is_free=True, price=0
        )

        self.paid_post = Post.objects.create(
            author=self.user, title="Платный пост", content="Платное содержание", is_free=False, price=999.99
        )

    def test_create_free_post(self):
        """Тест создания бесплатного поста"""
        self.assertEqual(self.free_post.title, "Бесплатный пост")
        self.assertTrue(self.free_post.is_free)
        self.assertEqual(self.free_post.price, 0)
        self.assertEqual(str(self.free_post), "Бесплатный пост (Free)")

    def test_create_paid_post(self):
        """Тест создания платного поста"""
        self.assertEqual(self.paid_post.title, "Платный пост")
        self.assertFalse(self.paid_post.is_free)
        self.assertEqual(self.paid_post.price, 999.99)
        self.assertEqual(str(self.paid_post), "Платный пост (Paid)")

    def test_can_view_free_post(self):
        """Тест доступа к бесплатному посту"""
        # Анонимный пользователь
        self.assertTrue(self.free_post.can_view(None))

        # Обычный пользователь
        regular_user = User.objects.create_user(phone_number="+79998887766", password="test123")
        self.assertTrue(self.free_post.can_view(regular_user))

        # Премиум пользователь
        regular_user.is_premium = True
        self.assertTrue(self.free_post.can_view(regular_user))

    def test_can_view_paid_post(self):
        """Тест доступа к платному посту"""
        # Анонимный пользователь
        self.assertFalse(self.paid_post.can_view(None))

        # Обычный пользователь
        regular_user = User.objects.create_user(phone_number="+79998887766", password="test123")
        self.assertFalse(self.paid_post.can_view(regular_user))

        # Премиум пользователь
        premium_user = User.objects.create_user(phone_number="+79998887777", password="test123")
        premium_user.is_premium = True
        premium_user.save()
        self.assertTrue(self.paid_post.can_view(premium_user))

        # Автор поста
        self.assertTrue(self.paid_post.can_view(self.user))

    def test_post_ordering(self):
        """Тест сортировки постов по дате"""
        # Удаляем существующие посты или учитываем их
        initial_count = Post.objects.count()

        Post.objects.create(author=self.user, title="Пост 1", content="Содержание 1", is_free=True)

        posts = Post.objects.all()
        self.assertEqual(posts.count(), initial_count + 1)

        # Проверяем, что сортировка по убыванию created_at
        for i in range(len(posts) - 1):
            self.assertGreaterEqual(posts[i].created_at, posts[i + 1].created_at)


class PostAPITests(APITestCase):
    """Тесты для API постов"""

    def setUp(self):
        self.client = APIClient()

        # Создаем пользователей
        self.author = User.objects.create_user(phone_number="+79123456789", password="author123")

        self.regular_user = User.objects.create_user(phone_number="+79998887766", password="user123")

        self.premium_user = User.objects.create_user(phone_number="+79998887777", password="premium123")
        self.premium_user.is_premium = True
        self.premium_user.save()

        # Создаем тестовые посты
        self.free_post = Post.objects.create(
            author=self.author,
            title="Бесплатный тестовый пост",
            content="Бесплатный контент для тестов",
            is_free=True,
            price=0,
        )

        self.paid_post = Post.objects.create(
            author=self.author,
            title="Платный тестовый пост",
            content="Платный контент для тестов",
            is_free=False,
            price=999.99,
        )

        self.list_url = reverse("post-list")
        self.detail_url = reverse("post-detail", kwargs={"pk": self.paid_post.pk})
        self.my_posts_url = reverse("post-my-posts")
        self.free_posts_url = reverse("post-free-posts")
        self.paid_posts_url = reverse("post-paid-posts")

    def get_token(self, user):
        """Получение JWT токена для пользователя"""
        response = self.client.post(
            reverse("user-login"),
            {
                "phone_number": user.phone_number,
                "password": (
                    "author123" if user == self.author else "user123" if user == self.regular_user else "premium123"
                ),
            },
            format="json",
        )
        return response.data["tokens"]["access"]

    def test_create_post_authenticated(self):
        """Успешное создание поста авторизованным пользователем"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        post_data = {"title": "Новый пост", "content": "Содержание нового поста", "is_free": True, "price": 0}

        response = self.client.post(self.list_url, post_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "Новый пост")
        # Проверяем, что пост создан в БД
        post = Post.objects.get(title="Новый пост")
        self.assertEqual(post.author.id, self.author.id)

    def test_create_post_unauthenticated(self):
        """Ошибка: создание поста без авторизации"""
        post_data = {"title": "Новый пост", "content": "Содержание", "is_free": True}

        response = self.client.post(self.list_url, post_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_paid_post_without_price(self):
        """Ошибка: создание платного поста без цены"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        post_data = {
            "title": "Платный пост",
            "content": "Содержание",
            "is_free": False,
            "price": 0,  # Цена не может быть 0 для платного поста
        }

        response = self.client.post(self.list_url, post_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_free_post_with_price(self):
        """Ошибка: создание бесплатного поста с ценой"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        post_data = {"title": "Бесплатный пост", "content": "Содержание", "is_free": True, "price": 100}

        response = self.client.post(self.list_url, post_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_posts_anonymous(self):
        """Анонимный пользователь видит только бесплатные посты"""
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный ответ
        if "results" in response.data:
            results = response.data["results"]
        else:
            results = response.data

        # Все посты в ответе должны быть бесплатными
        for post in results:
            self.assertTrue(post["is_free"])

    def test_list_posts_regular_user(self):
        """Обычный пользователь видит только бесплатные посты"""
        token = self.get_token(self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        for post in results:
            self.assertTrue(post["is_free"])

    def test_list_posts_premium_user(self):
        """Премиум пользователь видит все посты"""
        token = self.get_token(self.premium_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        has_free = any(post["is_free"] for post in results)
        has_paid = any(not post["is_free"] for post in results)
        self.assertTrue(has_free)
        self.assertTrue(has_paid)

    def test_retrieve_free_post_anonymous(self):
        """Анонимный пользователь может просматривать бесплатный пост"""
        url = reverse("post-detail", kwargs={"pk": self.free_post.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Бесплатный тестовый пост")
        self.assertTrue(response.data["can_view"])

    def test_retrieve_paid_post_anonymous(self):
        """Анонимный пользователь не может просматривать платный пост"""
        # ВАЖНО: используем реальный ID созданного поста!
        url = reverse("post-detail", kwargs={"pk": self.paid_post.pk})
        print(f"\n=== DEBUG TEST ===")
        print(f"Looking for post with ID: {self.paid_post.pk}")
        print(f"Post exists: {Post.objects.filter(pk=self.paid_post.pk).exists()}")
        print(f"Post title: {self.paid_post.title}")
        print(f"URL: {url}")

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_retrieve_paid_post_regular_user(self):
        """Обычный пользователь не может просматривать платный пост"""
        token = self.get_token(self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # ВАЖНО: используем реальный ID созданного поста!
        url = reverse("post-detail", kwargs={"pk": self.paid_post.pk})
        print(f"\n=== DEBUG TEST ===")
        print(f"Looking for post with ID: {self.paid_post.pk}")
        print(f"Post exists: {Post.objects.filter(pk=self.paid_post.pk).exists()}")

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_retrieve_paid_post_premium_user(self):
        """Премиум пользователь может просматривать платный пост"""
        token = self.get_token(self.premium_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        url = reverse("post-detail", kwargs={"pk": self.paid_post.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Платный тестовый пост")
        self.assertTrue(response.data["can_view"])

    def test_update_post_author(self):
        """Автор может обновить свой пост"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        url = reverse("post-detail", kwargs={"pk": self.free_post.pk})
        update_data = {"title": "Обновленный заголовок", "content": "Обновленное содержание"}

        response = self.client.patch(url, update_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Обновленный заголовок")

    def test_update_post_not_author(self):
        """Другой пользователь не может обновить пост"""
        token = self.get_token(self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        url = reverse("post-detail", kwargs={"pk": self.free_post.pk})
        update_data = {"title": "Обновленный заголовок"}

        response = self.client.patch(url, update_data, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_post_author(self):
        """Автор может удалить свой пост"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        url = reverse("post-detail", kwargs={"pk": self.free_post.pk})
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Post.objects.filter(pk=self.free_post.pk).exists())

    def test_delete_post_not_author(self):
        """Другой пользователь не может удалить пост"""
        token = self.get_token(self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        url = reverse("post-detail", kwargs={"pk": self.free_post.pk})
        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_my_posts_endpoint(self):
        """Эндпоинт my_posts возвращает только посты автора"""
        token = self.get_token(self.author)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.my_posts_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            posts = response.data["results"]
        else:
            posts = response.data

        # Все посты должны принадлежать автору
        for post in posts:
            self.assertEqual(post["author"], self.author.id)

    def test_free_posts_endpoint(self):
        """Эндпоинт free_posts возвращает только бесплатные посты"""
        response = self.client.get(self.free_posts_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            posts = response.data["results"]
        else:
            posts = response.data

        for post in posts:
            self.assertTrue(post["is_free"])

    def test_paid_posts_endpoint_unauthenticated(self):
        """Эндпоинт paid_posts недоступен без авторизации"""
        response = self.client.get(self.paid_posts_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_paid_posts_endpoint_regular_user(self):
        """Эндпоинт paid_posts недоступен обычному пользователю"""
        token = self.get_token(self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.paid_posts_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_paid_posts_endpoint_premium_user(self):
        """Эндпоинт paid_posts доступен премиум пользователю"""
        token = self.get_token(self.premium_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        response = self.client.get(self.paid_posts_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            posts = response.data["results"]
        else:
            posts = response.data

        for post in posts:
            self.assertFalse(post["is_free"])

    def test_filter_posts_by_is_free(self):
        """Фильтрация постов по is_free"""
        response = self.client.get(f"{self.list_url}?is_free=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        for post in results:
            self.assertTrue(post["is_free"])

    def test_search_posts(self):
        """Поиск постов по заголовку и содержанию"""
        response = self.client.get(f"{self.list_url}?search=Бесплатный")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        for post in results:
            self.assertTrue("Бесплатный" in post["title"] or "Бесплатный" in post["content"])

    def test_order_posts_by_price(self):
        """Сортировка постов по цене"""
        # Создаем посты с разными ценами
        Post.objects.create(author=self.author, title="Пост 1", content="Содержание 1", is_free=False, price=100)
        Post.objects.create(author=self.author, title="Пост 2", content="Содержание 2", is_free=False, price=200)

        response = self.client.get(f"{self.list_url}?ordering=price")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Проверяем, пагинированный это ответ или нет
        if isinstance(response.data, dict) and "results" in response.data:
            results = response.data["results"]
        else:
            results = response.data

        # Проверяем сортировку по возрастанию цены
        prices = []
        for post in results:
            # Конвертируем строку в число для сравнения
            if isinstance(post["price"], str):
                price_value = float(post["price"])
            else:
                price_value = post["price"]

            if price_value > 0:
                prices.append(price_value)

        self.assertEqual(prices, sorted(prices))

    def get_results(self, response):
        """Универсальный метод для получения результатов независимо от пагинации"""
        if hasattr(response.data, "get") and "results" in response.data:
            return response.data["results"]
        return response.data


class PermissionTests(TestCase):
    """Тесты для permission классов"""

    def setUp(self):
        self.user = User.objects.create_user(phone_number="+79123456789", password="test123")
        self.other_user = User.objects.create_user(phone_number="+79998887766", password="test123")

        self.post = Post.objects.create(
            author=self.user, title="Тестовый пост", content="Содержание", is_free=False, price=999
        )

        self.is_author_permission = IsAuthorOrReadOnly()
        self.can_view_paid_permission = CanViewPaidContent()

    def test_is_author_permission_safe_methods(self):
        """SAFE_METHODS доступны всем"""
        request = type("Request", (), {"method": "GET", "user": self.other_user})
        self.assertTrue(self.is_author_permission.has_object_permission(request, None, self.post))

    def test_is_author_permission_unsafe_methods_author(self):
        """Автор может изменять пост"""
        request = type("Request", (), {"method": "PUT", "user": self.user})
        self.assertTrue(self.is_author_permission.has_object_permission(request, None, self.post))

    def test_is_author_permission_unsafe_methods_not_author(self):
        """Не автор не может изменять пост"""
        request = type("Request", (), {"method": "DELETE", "user": self.other_user})
        self.assertFalse(self.is_author_permission.has_object_permission(request, None, self.post))

    def test_can_view_paid_content_free_post(self):
        """Бесплатный пост доступен всем"""
        free_post = Post.objects.create(author=self.user, title="Бесплатный", content="Контент", is_free=True)
        request = type("Request", (), {"user": None})
        self.assertTrue(self.can_view_paid_permission.has_object_permission(request, None, free_post))

    def test_can_view_paid_content_anonymous(self):
        """Аноним не может смотреть платный контент"""
        request = type("Request", (), {"user": None})
        self.assertFalse(self.can_view_paid_permission.has_object_permission(request, None, self.post))

    def test_can_view_paid_content_regular_user(self):
        """Обычный пользователь не может смотреть платный контент"""
        request = type("Request", (), {"user": self.other_user})
        self.assertFalse(self.can_view_paid_permission.has_object_permission(request, None, self.post))

    def test_can_view_paid_content_premium_user(self):
        """Премиум пользователь может смотреть платный контент"""
        premium_user = User.objects.create_user(phone_number="+79998887777", password="test123")
        premium_user.is_premium = True
        premium_user.save()

        request = type("Request", (), {"user": premium_user})
        self.assertTrue(self.can_view_paid_permission.has_object_permission(request, None, self.post))
