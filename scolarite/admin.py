from django.contrib import admin

from .models import Affectation, Classe, Enseignant, Etudiant, Filiere, Matiere, Periode

admin.site.register([Periode, Filiere, Enseignant])


@admin.register(Classe)
class ClasseAdmin(admin.ModelAdmin):
    list_display = ('nom', 'filiere', 'effectif')


@admin.register(Etudiant)
class EtudiantAdmin(admin.ModelAdmin):
    list_display = ('matricule', 'utilisateur', 'classe')
    search_fields = ('matricule', 'utilisateur__last_name', 'utilisateur__first_name')


@admin.register(Matiere)
class MatiereAdmin(admin.ModelAdmin):
    list_display = ('intitule', 'classe', 'periode', 'coefficient')
    list_filter = ('classe', 'periode')


@admin.register(Affectation)
class AffectationAdmin(admin.ModelAdmin):
    list_display = ('enseignant', 'matiere')
