
from django.db import models


class KnowledgeItem(models.Model):

    QUESTION_TYPES = [
        ('text', 'Text Question'),
        ('image', 'Image Question'),
    ]

    question = models.TextField(
        help_text="Enter the question the system should recognize."
    )

    answer = models.TextField(
        help_text="Enter the exact answer the system should return."
    )

    question_type = models.CharField(
        max_length=10,
        choices=QUESTION_TYPES,
        default='text'
    )

    image = models.ImageField(
        upload_to='leader_images/',
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.question

    class Meta:
        verbose_name = "Knowledge Item"
        verbose_name_plural = "Knowledge Items"
