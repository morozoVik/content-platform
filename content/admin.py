from datetime import timezone

from django.contrib import admin

from .models import Comment, CommentReport, Post


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    readonly_fields = ["author", "content", "created_at"]
    can_delete = False


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Админка для постов"""

    list_display = ("title", "author", "is_free", "price", "views", "created_at")
    list_filter = ("is_free", "created_at")
    search_fields = ("title", "content", "author__phone_number")
    raw_id_fields = ("author",)
    date_hierarchy = "created_at"
    readonly_fields = ("views",)
    inlines = [CommentInline]

    fieldsets = (
        (None, {"fields": ("title", "content", "author")}),
        ("Access Settings", {"fields": ("is_free", "price"), "description": "Configure access to this post"}),
        ("Statistics", {"fields": ("views",), "classes": ("collapse",)}),
    )


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Админка для комментариев"""

    list_display = ("id", "author", "post", "short_content", "created_at")
    list_filter = ("created_at",)
    search_fields = ("author__phone_number", "content", "post__title")
    readonly_fields = ("created_at", "updated_at")

    def short_content(self, obj):
        return obj.content[:50] + "..." if len(obj.content) > 50 else obj.content

    short_content.short_description = "Content"


@admin.register(CommentReport)
class CommentReportAdmin(admin.ModelAdmin):
    """Админка для жалоб на комментарии"""

    list_display = ("id", "comment", "reporter", "reason", "created_at", "is_resolved")
    list_filter = ("reason", "is_resolved", "created_at")
    search_fields = ("comment__content", "reporter__phone_number")
    readonly_fields = ("created_at",)

    actions = ["mark_as_resolved"]

    def mark_as_resolved(self, request, queryset):
        queryset.update(is_resolved=True, resolved_at=timezone.now(), resolved_by=request.user)
        self.message_user(request, f"{queryset.count()} жалоб отмечено как решенные")

    mark_as_resolved.short_description = "Отметить как решенные"
