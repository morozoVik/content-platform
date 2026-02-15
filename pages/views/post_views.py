from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from content.models import Post


def home_view(request):
    """Главная страница"""
    filter_type = request.GET.get("filter", "all")

    if request.user.is_authenticated and request.user.is_premium:
        posts = Post.objects.all()
    else:
        posts = Post.objects.filter(is_free=True)

    if filter_type == "free":
        posts = posts.filter(is_free=True)
    elif filter_type == "paid" and request.user.is_authenticated and request.user.is_premium:
        posts = posts.filter(is_free=False)

    return render(
        request,
        "pages/home.html",
        {
            "posts": posts.order_by("-created_at"),
            "filter": filter_type,
        },
    )


def post_detail_view(request, post_id):
    """Детальный просмотр поста"""
    post = get_object_or_404(Post, id=post_id)

    # Увеличиваем счетчик просмотров
    post.views += 1
    post.save()

    # Обработка AJAX запросов для комментариев
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return handle_comment_ajax(request, post)

    return render(
        request,
        "pages/post_detail.html",
        {
            "post": post,
            "comments": post.comments.all() if post.can_view(request.user) else [],
            "can_view": post.can_view(request.user),
        },
    )


def handle_comment_ajax(request, post):
    """Обработка AJAX для комментариев"""
    from .comment_views import handle_comment_ajax

    return handle_comment_ajax(request, post)


@login_required
def post_create_view(request):
    """Создание поста"""
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()
        is_free = request.POST.get("is_free") == "on"
        price = request.POST.get("price", 0)

        if not title or not content:
            messages.error(request, "Заполните все поля")
            return redirect("/post/create/")

        post = Post.objects.create(
            title=title, content=content, is_free=is_free, price=0 if is_free else float(price), author=request.user
        )
        messages.success(request, "Пост успешно создан!")
        return redirect(f"/post/{post.id}/")

    return render(request, "pages/post_form.html", {"is_edit": False})


@login_required
def post_edit_view(request, post_id):
    """Редактирование поста"""
    post = get_object_or_404(Post, id=post_id)

    if post.author != request.user:
        messages.error(request, "Нет прав для редактирования")
        return redirect(f"/post/{post.id}/")

    if request.method == "POST":
        post.title = request.POST.get("title", "").strip()
        post.content = request.POST.get("content", "").strip()
        post.is_free = request.POST.get("is_free") == "on"
        post.price = 0 if post.is_free else float(request.POST.get("price", 0))
        post.save()

        messages.success(request, "Пост успешно обновлен!")
        return redirect(f"/post/{post.id}/")

    return render(request, "pages/post_form.html", {"post": post, "is_edit": True})


@require_POST
@login_required
def post_delete_view(request, post_id):
    """Удаление поста"""
    try:
        post = get_object_or_404(Post, id=post_id)

        if post.author != request.user:
            return JsonResponse({"success": False, "error": "Нет прав"}, status=403)

        post.delete()
        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=500)
