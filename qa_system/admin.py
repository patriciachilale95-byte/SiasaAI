
from django.contrib import admin
from .models import KnowledgeItem


@admin.register(KnowledgeItem)
class KnowledgeItemAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'question',
        'question_type',
        'created_at'
    )

    list_filter = ('question_type', 'created_at')

    search_fields = ('question', 'answer')

    ordering = ('id',)
