from rest_framework import permissions


class IsAuthorOrReadOnly(permissions.BasePermission):
    """
    Разрешение на изменение только для автора поста.
    Все пользователи могут просматривать посты.
    """

    def has_object_permission(self, request, view, obj):
        # GET, HEAD, OPTIONS разрешены для всех
        if request.method in permissions.SAFE_METHODS:
            return True

        # PUT, PATCH, DELETE разрешены только автору
        return obj.author == request.user


class CanViewPaidContent(permissions.BasePermission):
    """
    Разрешение на просмотр платного контента.
    Платный контент доступен только премиум пользователям и автору.
    """

    def has_object_permission(self, request, view, obj):
        # Если пост бесплатный - доступен всем
        if obj.is_free:
            return True

        # Если пользователь не авторизован - нет доступа
        if not request.user or not request.user.is_authenticated:
            return False

        # Автор всегда может смотреть свой пост
        if obj.author == request.user:
            return True

        # Премиум пользователи могут смотреть платный контент
        return request.user.is_premium
