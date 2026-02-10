from django.contrib import admin
from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Админка для постов"""
    list_display = ('title', 'author', 'is_free', 'price', 'created_at')
    list_filter = ('is_free', 'created_at')
    search_fields = ('title', 'content', 'author__phone_number')
    raw_id_fields = ('author',)
    date_hierarchy = 'created_at'

    fieldsets = (
        (None, {
            'fields': ('title', 'content', 'author')
        }),
        ('Access Settings', {
            'fields': ('is_free', 'price'),
            'description': 'Configure access to this post'
        }),
    )