from django import template

register = template.Library()


@register.simple_tag
def get_user_display_name(user):
    """Получение отображаемого имени пользователя"""
    if not user or not user.is_authenticated:
        return "Гость"

    if user.first_name and user.last_name:
        return f"{user.first_name} {user.last_name}"
    if user.first_name:
        return user.first_name
    if user.last_name:
        return user.last_name
    return user.phone_number


@register.simple_tag
def get_user_initials(user):
    """Получение инициалов пользователя"""
    if not user or not user.is_authenticated:
        return "?"

    if user.first_name and user.last_name:
        return f"{user.first_name[0]}{user.last_name[0]}".upper()
    if user.first_name:
        return user.first_name[0].upper()
    if user.last_name:
        return user.last_name[0].upper()
    return user.phone_number[0].upper()


@register.simple_tag
def get_comment_initials(comment):
    """Получение инициалов автора комментария"""
    if not comment or not comment.author:
        return "?"

    user = comment.author
    if user.first_name and user.last_name:
        return f"{user.first_name[0]}{user.last_name[0]}".upper()
    if user.first_name:
        return user.first_name[0].upper()
    if user.last_name:
        return user.last_name[0].upper()
    return user.phone_number[0].upper()


@register.simple_tag
def get_comment_author_name(comment):
    """Получение имени автора комментария"""
    if not comment or not comment.author:
        return "Пользователь"

    user = comment.author
    if user.first_name and user.last_name:
        return f"{user.first_name} {user.last_name}"
    if user.first_name:
        return user.first_name
    if user.last_name:
        return user.last_name
    return user.phone_number


@register.filter
def can_view_post(user, post):
    """Проверка доступа к посту"""
    return post.can_view(user)
