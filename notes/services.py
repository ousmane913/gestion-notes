"""Logique métier : cycle brouillon > soumis > validé > publié.

Les vues (Django aujourd'hui, contrôleurs Laravel demain) appellent uniquement ces fonctions.
Elles lèvent ErreurMetier avec un message en français, affichable tel quel à l'utilisateur.
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from scolarite.models import Affectation, Etudiant

from .models import Evaluation, Journal, Note


class ErreurMetier(Exception):
    pass


def _journaliser(utilisateur, action, cible, ancienne=None, nouvelle=None):
    Journal.objects.create(
        utilisateur=utilisateur, action=action, cible_type=cible.__class__.__name__.lower(),
        cible_id=cible.pk, ancienne_valeur=None if ancienne is None else str(ancienne),
        nouvelle_valeur=None if nouvelle is None else str(nouvelle),
    )


def _frais(evaluation):
    """Relit l'évaluation en base (et la verrouille) pour ne jamais décider sur un état périmé."""
    return Evaluation.objects.select_for_update().select_related('matiere').get(pk=evaluation.pk)


def _exiger_admin(utilisateur):
    if utilisateur.role != 'admin':
        raise ErreurMetier("Cette action est réservée à l'administrateur.")


def _peut_saisir(utilisateur, evaluation):
    if utilisateur.role == 'admin':
        return True
    return utilisateur.role == 'enseignant' and Affectation.objects.filter(
        enseignant__utilisateur=utilisateur, matiere_id=evaluation.matiere_id).exists()


def _exiger_saisie(utilisateur, evaluation):
    if not _peut_saisir(utilisateur, evaluation):
        raise ErreurMetier("Vous n'êtes pas affecté à cette matière.")
    if evaluation.statut != Evaluation.BROUILLON:
        raise ErreurMetier("L'évaluation n'est plus modifiable : elle n'est plus à l'état brouillon.")


def _controler_valeur(evaluation, valeur):
    try:
        v = Decimal(str(valeur))
    except InvalidOperation:
        raise ErreurMetier('La note saisie n\'est pas un nombre.')
    if v != v.quantize(Decimal('0.01')):
        raise ErreurMetier('Une note a au plus deux décimales.')
    if v < 0 or v > evaluation.bareme:
        raise ErreurMetier(f'Une note doit être comprise entre 0 et {evaluation.bareme.normalize()}.')
    return v


@transaction.atomic
def creer_evaluation(utilisateur, matiere, type_evaluation, date_evaluation, bareme, coefficient):
    """Crée une évaluation à l'état brouillon (enseignant affecté à la matière, ou administrateur)."""
    affecte = Affectation.objects.filter(enseignant__utilisateur=utilisateur, matiere=matiere).exists()
    if not (utilisateur.role == 'admin' or (utilisateur.role == 'enseignant' and affecte)):
        raise ErreurMetier("Vous n'êtes pas affecté à cette matière.")
    bareme, coefficient = Decimal(str(bareme)), Decimal(str(coefficient))
    if bareme not in (Decimal(10), Decimal(20)):
        raise ErreurMetier('Le barème doit être 10 ou 20.')
    if coefficient <= 0:
        raise ErreurMetier('Le coefficient doit être positif.')
    return Evaluation.objects.create(matiere=matiere, type_evaluation=type_evaluation,
                                     date_evaluation=date_evaluation, bareme=bareme, coefficient=coefficient)


@transaction.atomic
def saisir_note(evaluation, etudiant, utilisateur, valeur=None, absent=False):
    """Enregistre la note d'un étudiant (brouillon). Un absent est marqué « à statuer »."""
    evaluation = _frais(evaluation)
    _exiger_saisie(utilisateur, evaluation)
    if etudiant.classe_id != evaluation.matiere.classe_id:
        raise ErreurMetier("Cet étudiant n'appartient pas à la classe de la matière.")
    if absent:
        valeur, absence = None, Note.A_STATUER
    else:
        absence = Note.AUCUNE
        valeur = None if valeur in (None, '') else _controler_valeur(evaluation, valeur)
    note, _ = Note.objects.update_or_create(
        evaluation=evaluation, etudiant=etudiant, defaults={'valeur': valeur, 'absence': absence})
    return note


@transaction.atomic
def soumettre(evaluation, utilisateur):
    evaluation = _frais(evaluation)
    _exiger_saisie(utilisateur, evaluation)
    notes = {n.etudiant_id: n for n in evaluation.notes.all()}
    manquants = [
        str(e.utilisateur) for e in Etudiant.objects.filter(classe_id=evaluation.matiere.classe_id)
        if e.pk not in notes or (notes[e.pk].valeur is None and notes[e.pk].absence == Note.AUCUNE)
    ]
    if manquants:
        raise ErreurMetier('Notes manquantes pour : ' + ', '.join(manquants) + '.')
    evaluation.statut, evaluation.soumis_le, evaluation.motif_renvoi = Evaluation.SOUMIS, timezone.now(), None
    evaluation.save()
    _journaliser(utilisateur, 'soumission', evaluation, Evaluation.BROUILLON, Evaluation.SOUMIS)
    return evaluation


@transaction.atomic
def renvoyer(evaluation, admin, motif):
    evaluation = _frais(evaluation)
    _exiger_admin(admin)
    if evaluation.statut != Evaluation.SOUMIS:
        raise ErreurMetier('Seule une évaluation soumise peut être renvoyée.')
    if not (motif or '').strip():
        raise ErreurMetier('Le motif du renvoi est obligatoire.')
    evaluation.statut, evaluation.motif_renvoi = Evaluation.BROUILLON, motif.strip()
    evaluation.save()
    _journaliser(admin, 'renvoi', evaluation, Evaluation.SOUMIS, Evaluation.BROUILLON)
    return evaluation


@transaction.atomic
def trancher_absence(note, decision, admin):
    """L'administration décide : justifiée (exclue du calcul) ou injustifiée (comptée zéro)."""
    _exiger_admin(admin)
    note.evaluation = _frais(note.evaluation)
    if decision not in (Note.JUSTIFIEE, Note.INJUSTIFIEE):
        raise ErreurMetier("La décision doit être « justifiée » ou « injustifiée ».")
    if note.absence == Note.AUCUNE:
        raise ErreurMetier("Cet étudiant n'est pas déclaré absent.")
    if note.evaluation.statut != Evaluation.SOUMIS:
        raise ErreurMetier("Les absences se tranchent tant que l'évaluation est à l'état soumis.")
    ancienne, note.absence = note.absence, decision
    note.save()
    _journaliser(admin, 'absence_tranchee', note, ancienne, decision)
    return note


@transaction.atomic
def valider(evaluation, admin):
    evaluation = _frais(evaluation)
    _exiger_admin(admin)
    if evaluation.statut != Evaluation.SOUMIS:
        raise ErreurMetier('Seule une évaluation soumise peut être validée.')
    restantes = evaluation.notes.filter(absence=Note.A_STATUER).count()
    if restantes:
        raise ErreurMetier(f'Validation impossible : {restantes} absence(s) restent à statuer.')
    evaluation.statut, evaluation.valide_le = Evaluation.VALIDE, timezone.now()
    evaluation.save()
    _journaliser(admin, 'validation', evaluation, Evaluation.SOUMIS, Evaluation.VALIDE)
    return evaluation


@transaction.atomic
def publier(evaluation, admin):
    evaluation = _frais(evaluation)
    _exiger_admin(admin)
    if evaluation.statut != Evaluation.VALIDE:
        raise ErreurMetier('Seule une évaluation validée peut être publiée.')
    evaluation.statut, evaluation.publie_le = Evaluation.PUBLIE, timezone.now()
    evaluation.save()
    _journaliser(admin, 'publication', evaluation, Evaluation.VALIDE, Evaluation.PUBLIE)
    return evaluation


@transaction.atomic
def depublier(evaluation, admin):
    evaluation = _frais(evaluation)
    _exiger_admin(admin)
    if evaluation.statut != Evaluation.PUBLIE:
        raise ErreurMetier("Seule une évaluation publiée peut être dépubliée.")
    evaluation.statut, evaluation.publie_le = Evaluation.VALIDE, None
    evaluation.save()
    _journaliser(admin, 'depublication', evaluation, Evaluation.PUBLIE, Evaluation.VALIDE)
    return evaluation


@transaction.atomic
def corriger_note(note, nouvelle_valeur, admin):
    """Correction d'une note publiée : réservée à l'administrateur, toujours journalisée."""
    _exiger_admin(admin)
    note.evaluation = _frais(note.evaluation)
    if note.evaluation.statut != Evaluation.PUBLIE:
        raise ErreurMetier("La correction concerne uniquement les notes publiées.")
    if note.absence != Note.AUCUNE:
        raise ErreurMetier("Cette note correspond à une absence : tranchez-la plutôt.")
    valeur = _controler_valeur(note.evaluation, nouvelle_valeur)
    ancienne, note.valeur = note.valeur, valeur
    note.save()
    _journaliser(admin, 'correction_note', note, ancienne, valeur.quantize(Decimal('0.01')))
    return note
