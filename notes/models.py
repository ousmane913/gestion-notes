from django.conf import settings
from django.db import models
from django.db.models import Q

from commun.models import Horodatage
from scolarite.models import Etudiant, Matiere


class TypeEvaluation(Horodatage):
    """Liste des types d'évaluation, gérée par l'administrateur."""
    libelle = models.CharField('libellé', max_length=60, unique=True)

    class Meta:
        db_table = 'types_evaluation'
        ordering = ['libelle']
        verbose_name = "type d'évaluation"
        verbose_name_plural = "types d'évaluation"

    def __str__(self):
        return self.libelle


class Evaluation(Horodatage):
    BROUILLON, SOUMIS, VALIDE, PUBLIE = 'brouillon', 'soumis', 'valide', 'publie'
    STATUTS = [(BROUILLON, 'Brouillon'), (SOUMIS, 'Soumis'), (VALIDE, 'Validé'), (PUBLIE, 'Publié')]

    matiere = models.ForeignKey(Matiere, on_delete=models.PROTECT, related_name='evaluations')
    type_evaluation = models.ForeignKey(TypeEvaluation, on_delete=models.PROTECT, related_name='evaluations')
    date_evaluation = models.DateField('date')
    bareme = models.DecimalField('barème', max_digits=4, decimal_places=2, default=20)
    coefficient = models.DecimalField(max_digits=4, decimal_places=2)
    statut = models.CharField(max_length=10, choices=STATUTS, default=BROUILLON)
    motif_renvoi = models.TextField(null=True, blank=True)
    soumis_le = models.DateTimeField(null=True, blank=True)
    valide_le = models.DateTimeField(null=True, blank=True)
    publie_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'evaluations'
        ordering = ['-date_evaluation']
        indexes = [models.Index(fields=['matiere', 'statut'], name='eval_matiere_statut')]
        constraints = [models.CheckConstraint(condition=Q(bareme__gt=0), name='evaluation_bareme_positif')]

    def __str__(self):
        return f'{self.type_evaluation} - {self.matiere.intitule} ({self.get_statut_display()})'


class Note(Horodatage):
    AUCUNE, A_STATUER, JUSTIFIEE, INJUSTIFIEE = 'aucune', 'a_statuer', 'justifiee', 'injustifiee'
    ABSENCES = [
        (AUCUNE, 'Présent'), (A_STATUER, 'Absent (à statuer)'),
        (JUSTIFIEE, 'Absence justifiée'), (INJUSTIFIEE, 'Absence injustifiée'),
    ]

    evaluation = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name='notes')
    etudiant = models.ForeignKey(Etudiant, on_delete=models.PROTECT, related_name='notes')
    valeur = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    absence = models.CharField(max_length=12, choices=ABSENCES, default=AUCUNE)

    class Meta:
        db_table = 'notes'
        constraints = [
            models.UniqueConstraint(fields=['evaluation', 'etudiant'], name='note_unique'),
            models.CheckConstraint(condition=Q(valeur__isnull=True) | Q(valeur__gte=0), name='note_valeur_positive'),
            models.CheckConstraint(condition=Q(absence='aucune') | Q(valeur__isnull=True), name='note_absent_sans_valeur'),
        ]

    def __str__(self):
        return f'{self.etudiant.matricule} : {self.valeur if self.valeur is not None else self.get_absence_display()}'


class Journal(models.Model):
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='journaux')
    action = models.CharField(max_length=50)
    cible_type = models.CharField(max_length=30)
    cible_id = models.BigIntegerField()
    ancienne_valeur = models.TextField(null=True, blank=True)
    nouvelle_valeur = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'journaux'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['cible_type', 'cible_id'], name='journal_cible')]

    def __str__(self):
        return f'{self.created_at:%d/%m/%Y %H:%M} {self.action}'
