from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ('username', 'last_name', 'first_name', 'email', 'role', 'is_active')
    list_filter = ('role', 'is_active')
    fieldsets = UserAdmin.fieldsets + (('Rôle', {'fields': ('role',)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Profil', {'fields': ('first_name', 'last_name', 'email', 'role')}),
    )
