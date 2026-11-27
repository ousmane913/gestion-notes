"""API JSON authentifiée pour l'application mobile Flutter."""
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from scolarite.models import Affectation, Etudiant, Matiere, Periode

from . import calculs, services
from .models import Evaluation, Journal, Note, TypeEvaluation

TOKEN_SALT = 'gestion_notes.mobile.v1'
TOKEN_MAX_AGE = 60 * 60 * 24


def _erreur(message, status=400):
    return JsonResponse({'error': message}, status=status)


def _corps_json(request):
    try:
        corps = json.loads(request.body or b'{}')
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, _erreur('Le corps de la requête doit être un JSON valide.')
    if not isinstance(corps, dict):
        return None, _erreur('Le corps JSON doit être un objet.')
    return corps, None


def _utilisateur(request):
    entete = request.headers.get('Authorization', '')
    scheme, _, jeton = entete.partition(' ')
    if scheme.lower() != 'bearer' or not jeton:
        return None
    try:
        donnees = signing.loads(jeton, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
        utilisateur = get_user_model().objects.get(pk=donnees['uid'], is_active=True)
    except (signing.BadSignature, signing.SignatureExpired, KeyError, TypeError, ValueError,
            get_user_model().DoesNotExist):
        return None
    if donnees.get('auth_hash') != utilisateur.get_session_auth_hash():
        return None
    return utilisateur


def mobile_api(*roles):
    def decorer(vue):
        @csrf_exempt
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            utilisateur = _utilisateur(request)
            if utilisateur is None:
                return _erreur('Authentification requise ou jeton expiré.', 401)
            if roles and utilisateur.role not in roles:
                return _erreur('Vous ne disposez pas des droits nécessaires.', 403)
            request.mobile_user = utilisateur
            try:
                return vue(request, *args, **kwargs)
            except Http404:
                return _erreur('Ressource introuvable.', 404)
            except services.ErreurMetier as erreur:
                return _erreur(str(erreur), 400)
        return enveloppe
    return decorer


def _profil_utilisateur(utilisateur):
    return {
        'id': utilisateur.pk,
        'username': utilisateur.get_username(),
        'name': str(utilisateur),
        'role': utilisateur.role,
    }


def _serialiser_evaluation(evaluation, a_statuer=0):
    return {
        'id': evaluation.pk,
        'subject': evaluation.matiere.intitule,
        'classroom': evaluation.matiere.classe.nom,
        'period': evaluation.matiere.periode.libelle,
        'type': evaluation.type_evaluation.libelle,
        'date': evaluation.date_evaluation.isoformat(),
        'bareme': str(evaluation.bareme),
        'coefficient': str(evaluation.coefficient),
        'status': evaluation.statut,
        'status_label': evaluation.get_statut_display(),
        'motif_renvoi': evaluation.motif_renvoi or '',
        'a_statuer': a_statuer,
    }


def _serialiser_note(note):
    etudiant = note.etudiant
    return {
        'id': note.pk,
        'student_id': etudiant.pk,
        'matricule': etudiant.matricule,
        'student_name': str(etudiant.utilisateur),
        'value': None if note.valeur is None else str(note.valeur),
        'absence': note.absence,
        'absence_label': note.get_absence_display(),
    }


@csrf_exempt
def connexion_mobile(request):
    if request.method != 'POST':
        return _erreur('Méthode non autorisée.', 405)
    corps, erreur = _corps_json(request)
    if erreur:
        return erreur
    identifiant = corps.get('username')
    mot_de_passe = corps.get('password')
    if not isinstance(identifiant, str) or not isinstance(mot_de_passe, str):
        return _erreur('Identifiant et mot de passe requis.', 400)
    utilisateur = authenticate(request, username=identifiant, password=mot_de_passe)
    if utilisateur is None or not utilisateur.is_active:
        return _erreur('Identifiant ou mot de passe incorrect.', 401)
    jeton = signing.dumps(
        {'uid': utilisateur.pk, 'auth_hash': utilisateur.get_session_auth_hash()},
        salt=TOKEN_SALT,
        compress=True,
    )
    return JsonResponse({
        'token': jeton,
        'expires_in': TOKEN_MAX_AGE,
        'user': _profil_utilisateur(utilisateur),
    })


@mobile_api()
def profil_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    return JsonResponse({'user': _profil_utilisateur(request.mobile_user)})


@mobile_api('etudiant')
def releve_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    etudiant = Etudiant.objects.filter(utilisateur=request.mobile_user).select_related(
        'classe').first()
    if etudiant is None:
        return _erreur("Votre compte n'est pas rattaché à un profil étudiant.", 404)

    periodes = list(Periode.objects.filter(matieres__classe=etudiant.classe)
                    .distinct().order_by('-date_debut'))
    periode_id = request.GET.get('period_id')
    periode = next((p for p in periodes if str(p.pk) == periode_id), None) if periode_id else None
    if periode_id and periode is None:
        return _erreur('Période introuvable pour votre classe.', 404)
    if periode is None and periodes:
        periode = periodes[0]

    releve = calculs.releve(etudiant, periode) if periode else {
        'lignes': [], 'moyenne_generale': None}
    lignes = [{
        'subject': ligne['matiere'].intitule,
        'coefficient': str(ligne['coefficient']),
        'average': None if ligne['moyenne'] is None else str(ligne['moyenne']),
        'status': ligne['etat'],
        'published_count': ligne['nb_publiees'],
        'evaluation_count': ligne['nb_evaluations'],
    } for ligne in releve['lignes']]

    notes = []
    if periode:
        notes = list(Note.objects.filter(
            etudiant=etudiant, evaluation__statut=Evaluation.PUBLIE,
            evaluation__matiere__periode=periode,
        ).select_related('evaluation__matiere', 'evaluation__type_evaluation')
          .order_by('evaluation__matiere__intitule', 'evaluation__date_evaluation'))
    details = []
    for note in notes:
        if note.absence == Note.JUSTIFIEE:
            valeur = 'Absent (justifié, exclu du calcul)'
        elif note.absence == Note.INJUSTIFIEE:
            valeur = 'Absent (injustifié, compte pour 0)'
        else:
            valeur = f'{note.valeur} / {note.evaluation.bareme}'
        details.append({
            'subject': note.evaluation.matiere.intitule,
            'type': note.evaluation.type_evaluation.libelle,
            'date': note.evaluation.date_evaluation.isoformat(),
            'value': valeur,
            'coefficient': str(note.evaluation.coefficient),
            'absence': note.absence != Note.AUCUNE,
        })

    classement = calculs.rang(etudiant, periode) if periode else None
    rang = None
    if classement and etudiant.classe.effectif:
        rang = {
            'position': classement['rang'],
            'ex_aequo': classement['ex_aequo'],
            'effectif': etudiant.classe.effectif,
            'provisoire': any(ligne['etat'] != 'complete' for ligne in releve['lignes']),
        }

    return JsonResponse({
        'student': {
            'name': str(etudiant.utilisateur),
            'matricule': etudiant.matricule,
            'classroom': etudiant.classe.nom,
        },
        'periods': [{
            'id': p.pk, 'label': p.libelle, 'academic_year': p.annee_universitaire,
        } for p in periodes],
        'selected_period_id': periode.pk if periode else None,
        'subjects': lignes,
        'general_average': (
            None if releve['moyenne_generale'] is None else str(releve['moyenne_generale'])),
        'published_subject_count': sum(1 for ligne in releve['lignes']
                                       if ligne['moyenne'] is not None),
        'rank': rang,
        'details': details,
    })


def _evaluations_enseignant(utilisateur):
    return Evaluation.objects.filter(
        matiere__affectations__enseignant__utilisateur=utilisateur)


@mobile_api('enseignant')
def evaluations_enseignant_mobile(request):
    if request.method == 'GET':
        evaluations = (_evaluations_enseignant(request.mobile_user)
                       .select_related('matiere__classe', 'matiere__periode', 'type_evaluation')
                       .order_by('-date_evaluation'))
        return JsonResponse({'evaluations': [
            _serialiser_evaluation(evaluation) for evaluation in evaluations]})
    if request.method != 'POST':
        return _erreur('Méthode non autorisée.', 405)

    corps, erreur = _corps_json(request)
    if erreur:
        return erreur
    try:
        matiere = Matiere.objects.get(pk=int(corps['subject_id']))
        type_evaluation = TypeEvaluation.objects.get(pk=int(corps['type_id']))
        date_evaluation = date.fromisoformat(str(corps['date']))
        bareme = Decimal(str(corps['bareme']))
        coefficient = Decimal(str(corps['coefficient']))
        if not bareme.is_finite() or not coefficient.is_finite():
            raise InvalidOperation
    except (KeyError, TypeError, ValueError, InvalidOperation,
            Matiere.DoesNotExist, TypeEvaluation.DoesNotExist):
        return _erreur('Les informations de l’évaluation sont invalides.')
    evaluation = services.creer_evaluation(
        request.mobile_user, matiere, type_evaluation, date_evaluation, bareme, coefficient)
    evaluation = _evaluations_enseignant(request.mobile_user).select_related(
        'matiere__classe', 'matiere__periode', 'type_evaluation').get(pk=evaluation.pk)
    return JsonResponse({'evaluation': _serialiser_evaluation(evaluation)}, status=201)


@mobile_api('enseignant')
def options_enseignant_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    matieres = (Matiere.objects.filter(
        affectations__enseignant__utilisateur=request.mobile_user)
        .select_related('classe', 'periode').order_by('intitule'))
    return JsonResponse({
        'subjects': [{
            'id': matiere.pk,
            'label': f'{matiere.intitule} — {matiere.classe.nom} ({matiere.periode.libelle})',
        } for matiere in matieres],
        'evaluation_types': [{
            'id': item.pk, 'label': item.libelle,
        } for item in TypeEvaluation.objects.order_by('libelle')],
    })


@mobile_api('enseignant')
def evaluation_enseignant_mobile(request, pk):
    evaluation = _evaluations_enseignant(request.mobile_user).filter(pk=pk).select_related(
        'matiere__classe', 'matiere__periode', 'type_evaluation').first()
    if evaluation is None:
        raise Http404

    if request.method == 'GET':
        notes = {note.etudiant_id: note for note in evaluation.notes.select_related(
            'etudiant__utilisateur')}
        etudiants = Etudiant.objects.filter(
            classe=evaluation.matiere.classe).select_related('utilisateur')
        return JsonResponse({
            'evaluation': _serialiser_evaluation(
                evaluation,
                evaluation.notes.filter(absence=Note.A_STATUER).count(),
            ),
            'students': [{
                'id': etudiant.pk,
                'matricule': etudiant.matricule,
                'name': str(etudiant.utilisateur),
                'value': str(notes[etudiant.pk].valeur)
                if etudiant.pk in notes and notes[etudiant.pk].valeur is not None else None,
                'absence': notes[etudiant.pk].absence if etudiant.pk in notes else Note.AUCUNE,
            } for etudiant in etudiants],
        })

    if request.method != 'POST':
        return _erreur('Méthode non autorisée.', 405)
    corps, erreur = _corps_json(request)
    if erreur:
        return erreur
    lignes = corps.get('notes')
    if not isinstance(lignes, list):
        return _erreur('La liste des notes est requise.')

    classe_ids = set(Etudiant.objects.filter(
        classe_id=evaluation.matiere.classe_id).values_list('pk', flat=True))
    ids_vus = set()
    lignes_validees = []
    for ligne in lignes:
        if not isinstance(ligne, dict):
            return _erreur('Chaque note doit être un objet JSON.')
        try:
            etudiant_id = int(ligne['student_id'])
        except (KeyError, TypeError, ValueError):
            return _erreur('Identifiant étudiant invalide.')
        if etudiant_id not in classe_ids or etudiant_id in ids_vus:
            return _erreur('Étudiant invalide ou dupliqué dans la liste.')
        ids_vus.add(etudiant_id)
        valeur = ligne.get('value')
        if valeur is not None:
            try:
                nombre = Decimal(str(valeur))
                if not nombre.is_finite():
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                return _erreur('Une note saisie n’est pas un nombre valide.')
        lignes_validees.append((etudiant_id, valeur, bool(ligne.get('absent', False))))

    with transaction.atomic():
        for etudiant_id, valeur, absent in lignes_validees:
            etudiant = Etudiant.objects.get(pk=etudiant_id)
            services.saisir_note(
                evaluation, etudiant, request.mobile_user, valeur=valeur, absent=absent)
        if corps.get('submit') is True:
            services.soumettre(evaluation, request.mobile_user)
    evaluation.refresh_from_db()
    return JsonResponse({
        'evaluation': _serialiser_evaluation(evaluation),
        'message': 'Notes soumises.' if evaluation.statut == Evaluation.SOUMIS
        else 'Brouillon enregistré.',
    })


@mobile_api('admin')
def evaluations_admin_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    evaluations = (Evaluation.objects.select_related(
        'matiere__classe', 'matiere__periode', 'type_evaluation')
        .annotate(a_statuer=Count('notes', filter=Q(notes__absence=Note.A_STATUER)))
        .order_by('-date_evaluation'))
    return JsonResponse({
        'counts': {
            statut: sum(1 for evaluation in evaluations if evaluation.statut == statut)
            for statut, _ in Evaluation.STATUTS
        },
        'evaluations': [
            _serialiser_evaluation(evaluation, evaluation.a_statuer)
            for evaluation in evaluations
        ],
    })


@mobile_api('admin')
def evaluation_admin_mobile(request, pk):
    evaluation = Evaluation.objects.filter(pk=pk).select_related(
        'matiere__classe', 'matiere__periode', 'type_evaluation').first()
    if evaluation is None:
        raise Http404
    if request.method == 'GET':
        notes = {note.etudiant_id: note for note in evaluation.notes.select_related(
            'etudiant__utilisateur')}
        etudiants = Etudiant.objects.filter(
            classe=evaluation.matiere.classe).select_related('utilisateur')
        return JsonResponse({
            'evaluation': _serialiser_evaluation(
                evaluation,
                evaluation.notes.filter(absence=Note.A_STATUER).count(),
            ),
            'students': [{
                **_serialiser_note(notes[etudiant.pk]), 'value': (
                    str(notes[etudiant.pk].valeur)
                    if notes[etudiant.pk].valeur is not None else None),
            } if etudiant.pk in notes else {
                'id': None, 'student_id': etudiant.pk, 'matricule': etudiant.matricule,
                'student_name': str(etudiant.utilisateur), 'value': None,
                'absence': Note.AUCUNE, 'absence_label': 'Présent',
            } for etudiant in etudiants],
        })

    if request.method != 'POST':
        return _erreur('Méthode non autorisée.', 405)
    corps, erreur = _corps_json(request)
    if erreur:
        return erreur
    action = corps.get('action')
    if action == 'absence':
        try:
            note = Note.objects.get(pk=int(corps['note_id']), evaluation=evaluation)
        except (KeyError, TypeError, ValueError, Note.DoesNotExist):
            return _erreur('Note introuvable pour cette évaluation.', 404)
        services.trancher_absence(note, corps.get('decision'), request.mobile_user)
    elif action == 'corriger':
        try:
            note = Note.objects.get(pk=int(corps['note_id']), evaluation=evaluation)
            valeur = Decimal(str(corps['value']))
            if not valeur.is_finite():
                raise InvalidOperation
        except (KeyError, TypeError, ValueError, InvalidOperation, Note.DoesNotExist):
            return _erreur('Note ou nouvelle valeur invalide.')
        services.corriger_note(note, valeur, request.mobile_user)
    elif action == 'renvoyer':
        services.renvoyer(evaluation, request.mobile_user, corps.get('motif', ''))
    elif action in ('valider', 'publier', 'depublier'):
        getattr(services, action)(evaluation, request.mobile_user)
    else:
        return _erreur('Action inconnue.')

    evaluation.refresh_from_db()
    return JsonResponse({
        'evaluation': _serialiser_evaluation(evaluation),
        'message': 'Action effectuée.',
    })


@mobile_api('admin')
def journal_admin_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    entrees = Journal.objects.select_related('utilisateur')[:200]
    return JsonResponse({'entries': [{
        'date': entree.created_at.isoformat(),
        'user': str(entree.utilisateur),
        'action': entree.action,
        'target': f'{entree.cible_type} n° {entree.cible_id}',
        'old_value': entree.ancienne_valeur or '',
        'new_value': entree.nouvelle_valeur or '',
    } for entree in entrees]})
