from django.db import models
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Post
from .permissions import CanViewPaidContent, IsAuthorOrReadOnly
from .serializers import PostCreateSerializer, PostSerializer


class PostViewSet(viewsets.ModelViewSet):
    """
    ViewSet для управления постами.
    """

    queryset = Post.objects.all()
    lookup_field = "pk"

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_free", "author"]
    search_fields = ["title", "content"]
    ordering_fields = ["created_at", "price"]
    ordering = ["-created_at"]

    def get_serializer_class(self):
        """Выбор сериализатора в зависимости от действия"""
        if self.action == "create":
            return PostCreateSerializer
        return PostSerializer

    def get_permissions(self):
        """
        Определяем permissions в зависимости от действия.
        """
        if self.action in ["create", "update", "partial_update", "destroy"]:
            permission_classes = [permissions.IsAuthenticated, IsAuthorOrReadOnly]
        elif self.action in ["list", "retrieve"]:
            permission_classes = [CanViewPaidContent]
        elif self.action == "free_posts":
            permission_classes = [permissions.AllowAny]
        elif self.action == "paid_posts":
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated]

        return [permission() for permission in permission_classes]

    def get_queryset(self):
        """
        Фильтрация постов в зависимости от пользователя.
        """
        queryset = super().get_queryset().select_related("author")
        user = self.request.user

        # Для специальных эндпоинтов
        if getattr(self, "action", None) == "free_posts":
            return queryset.filter(is_free=True)

        if getattr(self, "action", None) == "paid_posts":
            return queryset.filter(is_free=False)

        if getattr(self, "action", None) == "my_posts":
            if user.is_authenticated:
                return queryset.filter(author=user)
            return queryset.none()

        # Для list - фильтруем по правам
        if not user or not user.is_authenticated:
            return queryset.filter(is_free=True)

        if user.is_premium:
            return queryset

        return queryset.filter(models.Q(is_free=True) | models.Q(author=user))

    def retrieve(self, request, *args, **kwargs):
        """
        Получение деталей поста с проверкой доступа.
        """
        post_id = kwargs.get("pk")
        instance = get_object_or_404(Post, pk=post_id)

        # Проверяем, может ли пользователь просматривать пост
        if not instance.can_view(request.user):
            return Response(
                {"detail": "You don't have permission to view this content. Upgrade to premium."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def my_posts(self, request):
        """Посты текущего пользователя"""
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.AllowAny])
    def free_posts(self, request):
        """Только бесплатные посты - доступно всем"""
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def paid_posts(self, request):
        """Только платные посты - только для премиум"""
        if not request.user.is_premium:
            return Response({"detail": "Premium subscription required."}, status=status.HTTP_403_FORBIDDEN)
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
