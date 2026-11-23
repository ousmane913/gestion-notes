"""Jeu de données de test commun aux versions Django et Laravel.

Les moyennes attendues (calculées à la main) sont dans le README et dans notes/tests.py.
Mot de passe de tous les comptes : motdepasse123
"""
from datetime import date
from decimal import Decimal as D

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from comptes.models import Utilisateur
from notes.models import Evaluation, Note, TypeEvaluation
from scolarite.models import Affectation, Classe, Enseignant, Etudiant, Filiere, Matiere, Periode

MOT_DE_PASSE = 'motdepasse123'
ETUDIANTS = [('21INF001', 'Aya', 'Kouassi'), ('21INF002', 'Ibrahim', 'Traoré'), ('21INF003', 'Mariam', 'Koné'),
             ('21INF004', 'Kévin', 'Yao'), ('21INF005', 'Fatou', 'Bamba')]
# Valeur, ou 'J' (absence justifiée), 'I' (injustifiée), 'S' (à statuer)
NOTES = {
    ('Java', 'Devoir 1'): ['15', '12.5', '17', '10', '14'],
    ('Java', 'Examen S1'): ['16', '11', '18', 'S', '13'],
    ('Probabilités', 'Devoir 1'): ['13', '11', '15', '12', '9'],
    ('Probabilités', 'Examen S1'): ['14', '10', '16', '11', '12'],
    ('Intelligence artificielle', 'Devoir 1'): ['7', '6', '9', 'I', '8'],
    ('Intelligence artificielle', 'Examen S1'): ['14', '13', '16', '12', 'J'],
}
# matière, nom, type, date, barème, coefficient, statut
EVALUATIONS = [
    ('Java', 'Devoir 1', 'Devoir', date(2026, 10, 15), 20, 1, 'publie'),
    ('Java', 'Examen S1', 'Examen', date(2026, 11, 12), 20, 2, 'soumis'),
    ('Probabilités', 'Devoir 1', 'Devoir', date(2026, 10, 16), 20, 1, 'publie'),
    ('Probabilités', 'Examen S1', 'Examen', date(2026, 11, 13), 20, 2, 'valide'),
    ('Intelligence artificielle', 'Devoir 1', 'Devoir', date(2026, 10, 17), 10, 1, 'publie'),
    ('Intelligence artificielle', 'Examen S1', 'Examen', date(2026, 11, 14), 20, 2, 'publie'),
    ('Statistiques', 'Devoir 1', 'Devoir', date(2026, 10, 18), 20, 1, 'brouillon'),
]


def _utilisateur(username, prenom, nom, role, staff=False):
    u, cree = Utilisateur.objects.get_or_create(username=username, defaults={
        'first_name': prenom, 'last_name': nom, 'role': role, 'is_staff': staff, 'is_superuser': staff,
        'email': f'{username.lower()}@exemple.ci'})
    if cree:
        u.set_password(MOT_DE_PASSE)
        u.save()
    return u


class Command(BaseCommand):
    help = 'Charge le jeu de données de test (idempotent).'

    @transaction.atomic
    def handle(self, *args, **options):
        _utilisateur('admin', 'Admin', 'Principal', 'admin', staff=True)
        ens = {nom: Enseignant.objects.get_or_create(utilisateur=_utilisateur(nom, 'Enseignant', nom[-1].upper(), 'enseignant'))[0]
               for nom in ('ensa', 'ensb')}
        filiere, _ = Filiere.objects.get_or_create(nom='Informatique')
        classe, _ = Classe.objects.get_or_create(nom='L2 Informatique', filiere=filiere, defaults={'effectif': 5})
        periode, _ = Periode.objects.get_or_create(libelle='Semestre 1', annee_universitaire='2026-2027',
                                                   defaults={'date_debut': date(2026, 9, 28), 'date_fin': date(2027, 2, 12)})
        types = {t: TypeEvaluation.objects.get_or_create(libelle=t)[0] for t in ('Devoir', 'TP', 'Examen', 'Projet')}
        etudiants = [Etudiant.objects.get_or_create(
            utilisateur=_utilisateur(mat, prenom, nom, 'etudiant'), defaults={'classe': classe, 'matricule': mat})[0]
            for mat, prenom, nom in ETUDIANTS]
        matieres = {}
        for intitule, coef, prof in [('Java', 3, 'ensa'), ('Probabilités', 2, 'ensb'),
                                     ('Intelligence artificielle', 3, 'ensa'), ('Statistiques', 2, 'ensb')]:
            m, _ = Matiere.objects.get_or_create(intitule=intitule, classe=classe, periode=periode,
                                                 defaults={'coefficient': coef})
            Affectation.objects.get_or_create(enseignant=ens[prof], matiere=m)
            matieres[intitule] = m
        for intitule, nom, type_, jour, bareme, coef, statut in EVALUATIONS:
            maintenant = timezone.now()
            ev, _ = Evaluation.objects.get_or_create(
                matiere=matieres[intitule], type_evaluation=types[type_], date_evaluation=jour,
                defaults={'bareme': bareme, 'coefficient': coef, 'statut': statut,
                          'soumis_le': maintenant if statut != 'brouillon' else None,
                          'valide_le': maintenant if statut in ('valide', 'publie') else None,
                          'publie_le': maintenant if statut == 'publie' else None})
            for etudiant, brut in zip(etudiants, NOTES.get((intitule, nom), [])):
                absence = {'J': 'justifiee', 'I': 'injustifiee', 'S': 'a_statuer'}.get(brut, 'aucune')
                Note.objects.update_or_create(evaluation=ev, etudiant=etudiant, defaults={
                    'valeur': D(brut) if absence == 'aucune' else None, 'absence': absence})
        self.stdout.write(self.style.SUCCESS(
            f'Données de test chargées. Comptes : admin, ensa, ensb, 21INF001 à 21INF005 (mot de passe {MOT_DE_PASSE}).'))
