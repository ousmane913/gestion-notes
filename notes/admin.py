from django.contrib import admin

from .models import Evaluation, Journal, Note, TypeEvaluation

admin.site.register(TypeEvaluation)


class NoteInline(admin.TabularInline):
    model = Note
    extra = 0


@admin.register(Evaluation)
class EvaluationAdmin(admin.ModelAdmin):
    list_display = ('matiere', 'type_evaluation', 'date_evaluation', 'bareme', 'coefficient', 'statut')
    list_filter = ('statut', 'matiere')
    inlines = [NoteInline]


@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'utilisateur', 'action', 'cible_type', 'cible_id')
    readonly_fields = [f.name for f in Journal._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
