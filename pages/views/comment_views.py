import json
import logging

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from content.models import Comment

logger = logging.getLogger(__name__)


def handle_comment_ajax(request, post):
    """Обработка AJAX запросов для комментариев"""
    if request.method == "GET":
        return get_comments(request, post)

    if request.method == "POST" and request.user.is_authenticated:
        return create_comment(request, post)

    return JsonResponse({"error": "Метод не поддерживается"}, status=405)


def get_comments(request, post):
    """Получение комментариев"""
    if not post.can_view(request.user):
        return JsonResponse({"comments": []})

    comments = post.comments.all()
    return JsonResponse({"comments": [format_comment(c, request.user, post) for c in comments]})


def create_comment(request, post):
    """Создание комментария"""
    if not post.can_view(request.user):
        return JsonResponse({"error": "Нет доступа"}, status=403)

    try:
        data = json.loads(request.body)
        content = data.get("content", "").strip()

        if not content:
            return JsonResponse({"error": "Комментарий не может быть пустым"}, status=400)

        if len(content) > 1000:
            return JsonResponse({"error": "Комментарий слишком длинный"}, status=400)

        comment = Comment.objects.create(post=post, author=request.user, content=content)

        return JsonResponse(format_comment(comment, request.user, post))

    except json.JSONDecodeError:
        return JsonResponse({"error": "Неверный формат данных"}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


def format_comment(comment, user, post):
    """Форматирование комментария для JSON ответа"""
    author_name = comment.author.first_name or comment.author.last_name or comment.author.phone_number

    return {
        "id": comment.id,
        "author": author_name,
        "author_id": comment.author.id,
        "content": comment.content,
        "created_at": comment.created_at.strftime("%d.%m.%Y %H:%M"),
        "is_author": comment.author == post.author,
        "is_my_comment": user.is_authenticated and comment.author == user,
        "is_premium": comment.author.is_premium,
        "initials": (
            comment.author.first_name[0]
            if comment.author.first_name
            else comment.author.last_name[0] if comment.author.last_name else comment.author.phone_number[0]
        ).upper(),
    }


@login_required
@require_POST
def comment_edit_view(request, comment_id):
    """Редактирование комментария"""
    try:
        comment = get_object_or_404(Comment, id=comment_id)

        if comment.author != request.user:
            return JsonResponse({"success": False, "error": "Нет прав"}, status=403)

        data = json.loads(request.body)
        new_content = data.get("content", "").strip()

        if not new_content:
            return JsonResponse({"success": False, "error": "Комментарий не может быть пустым"}, status=400)

        if len(new_content) > 1000:
            return JsonResponse({"success": False, "error": "Комментарий слишком длинный"}, status=400)

        comment.content = new_content
        comment.save()

        return JsonResponse(
            {
                "success": True,
                "id": comment.id,
                "content": comment.content,
                "updated_at": comment.updated_at.strftime("%d.%m.%Y %H:%M"),
            }
        )
    except json.JSONDecodeError:
        return JsonResponse({"success": False, "error": "Неверный формат данных"}, status=400)
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def comment_delete_view(request, comment_id):
    """Удаление комментария"""
    try:
        comment = get_object_or_404(Comment, id=comment_id)

        if comment.author != request.user and comment.post.author != request.user:
            return JsonResponse({"success": False, "error": "Нет прав"}, status=403)

        comment.delete()
        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)


@login_required
@require_POST
def comment_report_view(request, comment_id):
    """Отправка жалобы на комментарий"""
    try:
        comment = get_object_or_404(Comment, id=comment_id)

        # Проверяем, не жаловался ли уже этот пользователь
        from content.models import CommentReport

        existing_report = CommentReport.objects.filter(comment=comment, reporter=request.user).first()

        if existing_report:
            return JsonResponse({"success": False, "error": "Вы уже отправляли жалобу на этот комментарий"}, status=400)

        # Получаем причину из POST данных (опционально)
        data = json.loads(request.body) if request.body else {}
        reason = data.get("reason", "other")

        # Создаем жалобу
        report = CommentReport.objects.create(comment=comment, reporter=request.user, reason=reason)

        logger.info(f"User {request.user.id} reported comment {comment_id}, report #{report.id}")

        return JsonResponse({"success": True, "message": "Жалоба отправлена модератору", "report_id": report.id})

    except Comment.DoesNotExist:
        return JsonResponse({"success": False, "error": "Комментарий не найден"}, status=404)
    except json.JSONDecodeError:
        # Если нет JSON тела, все равно создаем жалобу
        from content.models import CommentReport

        report = CommentReport.objects.create(comment=comment, reporter=request.user, reason="other")

        return JsonResponse({"success": True, "message": "Жалоба отправлена модератору", "report_id": report.id})
    except Exception as e:
        logger.error(f"Error in comment_report_view: {str(e)}")
        return JsonResponse({"success": False, "error": "Ошибка при отправке жалобы"}, status=500)
