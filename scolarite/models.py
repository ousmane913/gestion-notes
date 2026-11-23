from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from commun.models import Horodatage


class Periode(Horodatage):
    libelle = models.CharField('libellé', max_length=50)
    annee_universitaire = models.CharField('année universitaire', max_length=9)
    date_debut = models.DateField('début')
    date_fin = models.DateField('fin')

    class Meta:
        db_table = 'periodes'
        ordering = ['-annee_universitaire', 'date_debut']

    def __str__(self):
        return f'{self.libelle} ({self.annee_universitaire})'


class Filiere(Horodatage):
    nom = models.CharField(max_length=120, unique=True)

    class Meta:
        db_table = 'filieres'
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Classe(Horodatage):
    nom = models.CharField(max_length=120)
    filiere = models.ForeignKey(Filiere, on_delete=models.PROTECT, related_name='classes')
    effectif = models.PositiveIntegerField(
        'effectif', null=True, blank=True, validators=[MinValueValidator(1)],
        help_text="Nombre d'étudiants de la classe, saisi par l'administration. Le rang n'est affiché qu'une fois renseigné.")

    class Meta:
        db_table = 'classes'
        ordering = ['nom']
        constraints = [models.UniqueConstraint(fields=['nom', 'filiere'], name='classe_unique_par_filiere')]

    def clean(self):
        if self.effectif is not None and self.pk:
            inscrits = self.etudiants.count()
            if self.effectif < inscrits:
                raise ValidationError({'effectif': f"L'effectif ne peut pas être inférieur au nombre d'étudiants "
                                                   f"déjà inscrits dans l'application ({inscrits})."})

    def __str__(self):
        return self.nom


class Etudiant(Horodatage):
    utilisateur = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='profil_etudiant')
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT, related_name='etudiants')
    matricule = models.CharField(max_length=30, unique=True)

    class Meta:
        db_table = 'etudiants'
        ordering = ['utilisateur__last_name', 'utilisateur__first_name']

    def __str__(self):
        return f'{self.utilisateur} ({self.matricule})'


class Enseignant(Horodatage):
    utilisateur = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='profil_enseignant')

    class Meta:
        db_table = 'enseignants'

    def __str__(self):
        return str(self.utilisateur)


class Matiere(Horodatage):
    """Une matière appartient à une seule classe (donc à une filière) et à une période."""
    intitule = models.CharField('intitulé', max_length=120)
    coefficient = models.DecimalField(max_digits=4, decimal_places=2)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT, related_name='matieres')
    periode = models.ForeignKey(Periode, on_delete=models.PROTECT, related_name='matieres')

    class Meta:
        db_table = 'matieres'
        ordering = ['intitule']
        constraints = [
            models.UniqueConstraint(fields=['intitule', 'classe', 'periode'], name='matiere_unique'),
            models.CheckConstraint(condition=Q(coefficient__gt=0), name='matiere_coefficient_positif'),
        ]

    def __str__(self):
        return f'{self.intitule} - {self.classe}'


class Affectation(Horodatage):
    enseignant = models.ForeignKey(Enseignant, on_delete=models.PROTECT, related_name='affectations')
    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT, related_name='affectations')

    class Meta:
        db_table = 'affectations'
        constraints = [models.UniqueConstraint(fields=['enseignant', 'matiere'], name='affectation_unique')]

    def __str__(self):
        return f'{self.enseignant} → {self.matiere}'
