from rest_framework import serializers

from .models import Comment, Post


class CommentSerializer(serializers.ModelSerializer):
    """Сериализатор для комментариев"""

    author_info = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "post", "author", "author_info", "content", "created_at", "updated_at"]
        read_only_fields = ["author", "created_at", "updated_at"]

    def get_author_info(self, obj):
        """Информация об авторе комментария"""
        return {"id": obj.author.id, "phone_number": obj.author.phone_number, "is_premium": obj.author.is_premium}


class PostSerializer(serializers.ModelSerializer):
    """Сериализатор для постов"""

    author_info = serializers.SerializerMethodField(read_only=True)
    can_view = serializers.SerializerMethodField(read_only=True)
    comments = CommentSerializer(many=True, read_only=True)
    comments_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Post
        fields = [
            "id",
            "title",
            "content",
            "created_at",
            "updated_at",
            "is_free",
            "price",
            "author",
            "author_info",
            "can_view",
            "comments",
            "comments_count",
        ]
        read_only_fields = ["author", "created_at", "updated_at", "author_info", "can_view"]

    def get_author_info(self, obj):
        """Информация об авторе"""
        return {"id": obj.author.id, "phone_number": obj.author.phone_number, "is_premium": obj.author.is_premium}

    def get_can_view(self, obj):
        """Проверяет, может ли текущий пользователь просматривать пост"""
        request = self.context.get("request")
        if request:
            user = request.user
            return obj.can_view(user)
        return False

    def get_comments_count(self, obj):
        """Количество комментариев"""
        return obj.comments.count()


class PostCreateSerializer(serializers.ModelSerializer):
    """Сериализатор для создания поста (упрощенный)"""

    class Meta:
        model = Post
        fields = ["title", "content", "is_free", "price"]

    def validate_price(self, value):
        """Валидация цены"""
        if value < 0:
            raise serializers.ValidationError("Price cannot be negative")
        return value

    def validate(self, attrs):
        """Валидация данных"""
        is_free = attrs.get("is_free", True)
        price = attrs.get("price", 0)

        if is_free and price > 0:
            raise serializers.ValidationError({"price": "Price must be 0 for free posts"})

        if not is_free and price <= 0:
            raise serializers.ValidationError({"price": "Price must be greater than 0 for paid posts"})

        return attrs

    def create(self, validated_data):
        """Создание поста с автоматическим назначением автора"""
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["author"] = request.user
        return super().create(validated_data)
