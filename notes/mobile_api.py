"""API JSON authentifiée pour l'application mobile Flutter."""
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from scolarite.models import Affectation, Classe, Enseignant, Etudiant, Filiere, Matiere, Periode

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


def _admin_ressources():
    affectations = Affectation.objects.select_related(
        'enseignant__utilisateur', 'matiere__classe', 'matiere__periode')
    return {
        'programs': [{
            'id': filiere.pk,
            'name': filiere.nom,
            'class_count': filiere.mobile_class_count,
        } for filiere in Filiere.objects.annotate(
            mobile_class_count=Count('classes')).order_by('nom')],
        'classes': [{
            'id': classe.pk,
            'name': classe.nom,
            'program_id': classe.filiere_id,
            'program_name': classe.filiere.nom,
            'headcount': classe.effectif,
            'enrolled_count': classe.mobile_enrolled_count,
        } for classe in Classe.objects.select_related('filiere').annotate(
            mobile_enrolled_count=Count('etudiants')).order_by('nom')],
        'periods': [{
            'id': periode.pk,
            'label': periode.libelle,
            'academic_year': periode.annee_universitaire,
            'start_date': periode.date_debut.isoformat(),
            'end_date': periode.date_fin.isoformat(),
        } for periode in Periode.objects.order_by('-annee_universitaire', 'date_debut')],
        'subjects': [{
            'id': matiere.pk,
            'title': matiere.intitule,
            'coefficient': str(matiere.coefficient),
            'class_id': matiere.classe_id,
            'class_name': matiere.classe.nom,
            'period_id': matiere.periode_id,
            'period_label': matiere.periode.libelle,
            'teacher_ids': [affectation.enseignant_id
                            for affectation in matiere.affectations.all()],
            'teacher_names': [str(affectation.enseignant)
                              for affectation in matiere.affectations.all()],
        } for matiere in Matiere.objects.select_related(
            'classe', 'periode').prefetch_related(
                'affectations__enseignant__utilisateur').order_by('intitule')],
        'teachers': [{
            'id': enseignant.pk,
            'user_id': enseignant.utilisateur_id,
            'username': enseignant.utilisateur.get_username(),
            'name': str(enseignant.utilisateur),
            'email': enseignant.utilisateur.email,
            'active': enseignant.utilisateur.is_active,
            'assignment_count': enseignant.mobile_assignment_count,
        } for enseignant in Enseignant.objects.select_related(
            'utilisateur').annotate(mobile_assignment_count=Count(
                'affectations')).order_by('utilisateur__last_name', 'utilisateur__first_name')],
        'students': [{
            'id': etudiant.pk,
            'user_id': etudiant.utilisateur_id,
            'username': etudiant.utilisateur.get_username(),
            'name': str(etudiant.utilisateur),
            'email': etudiant.utilisateur.email,
            'active': etudiant.utilisateur.is_active,
            'matricule': etudiant.matricule,
            'class_id': etudiant.classe_id,
            'class_name': etudiant.classe.nom,
            'program_name': etudiant.classe.filiere.nom,
        } for etudiant in Etudiant.objects.select_related(
            'utilisateur', 'classe__filiere').order_by(
                'utilisateur__last_name', 'utilisateur__first_name')],
        'assignments': [{
            'id': affectation.pk,
            'teacher_id': affectation.enseignant_id,
            'teacher_name': str(affectation.enseignant),
            'subject_id': affectation.matiere_id,
            'subject_name': affectation.matiere.intitule,
            'class_name': affectation.matiere.classe.nom,
            'period_label': affectation.matiere.periode.libelle,
        } for affectation in affectations.order_by(
            'enseignant__utilisateur__last_name',
            'matiere__classe__nom', 'matiere__intitule')],
        'evaluation_types': [{
            'id': item.pk,
            'label': item.libelle,
        } for item in TypeEvaluation.objects.order_by('libelle')],
    }


@mobile_api('admin')
def donnees_admin_mobile(request):
    if request.method != 'GET':
        return _erreur('Méthode non autorisée.', 405)
    return JsonResponse({'resources': _admin_ressources()})


def _admin_texte(corps, cle, libelle, obligatoire=True):
    valeur = corps.get(cle)
    if not isinstance(valeur, str):
        if not obligatoire and valeur is None:
            return None
        raise ValueError(f'Le champ {libelle} est invalide.')
    valeur = valeur.strip()
    if obligatoire and not valeur:
        raise ValueError(f'Le champ {libelle} est obligatoire.')
    return valeur or None


def _admin_entier(corps, cle, libelle, obligatoire=True):
    valeur = corps.get(cle)
    if valeur in (None, '') and not obligatoire:
        return None
    try:
        entier = int(valeur)
    except (TypeError, ValueError):
        raise ValueError(f'Le champ {libelle} doit être un nombre entier.')
    if entier < 1:
        raise ValueError(f'Le champ {libelle} doit être supérieur à zéro.')
    return entier


def _admin_decimal(corps, cle, libelle):
    try:
        valeur = Decimal(str(corps.get(cle)))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f'Le champ {libelle} doit être un nombre valide.')
    if not valeur.is_finite() or valeur <= 0:
        raise ValueError(f'Le champ {libelle} doit être supérieur à zéro.')
    return valeur


def _admin_date(corps, cle, libelle):
    try:
        return date.fromisoformat(str(corps.get(cle)))
    except (TypeError, ValueError):
        raise ValueError(f'Le champ {libelle} doit être une date valide.')


def _admin_modele(model, pk, label):
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist:
        raise ValueError(f'{label} introuvable.')


def _admin_erreur_validation(erreur):
    if hasattr(erreur, 'message_dict'):
        return ' '.join(
            f'{champ}: {", ".join(messages)}'
            for champ, messages in erreur.message_dict.items())
    return ' '.join(erreur.messages)


def _admin_personne(corps, role, profil=None):
    Utilisateur = get_user_model()
    donnees = {
        'first_name': _admin_texte(corps, 'first_name', 'prénom'),
        'last_name': _admin_texte(corps, 'last_name', 'nom'),
        'email': _admin_texte(corps, 'email', 'e-mail'),
    }
    if profil is None:
        username = _admin_texte(
            corps, 'username', 'identifiant',
            obligatoire=role != Utilisateur.ETUDIANT)
        if role == Utilisateur.ETUDIANT:
            username = username or _admin_texte(corps, 'matricule', 'matricule')
        password = _admin_texte(corps, 'password', 'mot de passe')
        utilisateur = Utilisateur(username=username, role=role, **donnees)
        validate_password(password, user=utilisateur)
        utilisateur.set_password(password)
    else:
        utilisateur = profil.utilisateur
        utilisateur.role = role
        utilisateur.first_name = donnees['first_name']
        utilisateur.last_name = donnees['last_name']
        utilisateur.email = donnees['email']
        active = corps.get('active')
        if not isinstance(active, bool):
            raise ValueError('Le statut du compte est invalide.')
        utilisateur.is_active = active

    utilisateur.full_clean()
    utilisateur.save()
    return utilisateur


def _admin_modifier_ressource(resource, action, corps):
    if not isinstance(corps, dict):
        raise ValueError('Les données de la ressource sont invalides.')

    identifiant = corps.get('id')
    creation = action == 'create'
    if action not in ('create', 'update', 'delete'):
        raise ValueError('Action inconnue.')
    if not creation:
        if isinstance(identifiant, bool) or not str(identifiant or '').isdigit():
            raise ValueError("L'identifiant de la ressource est invalide.")
        identifiant = int(identifiant)

    mapping = {
        'programs': (Filiere, 'Filière'),
        'classes': (Classe, 'Classe'),
        'periods': (Periode, 'Période'),
        'subjects': (Matiere, 'Matière'),
        'assignments': (Affectation, 'Affectation'),
        'evaluation_types': (TypeEvaluation, "Type d’évaluation"),
        'teachers': (Enseignant, 'Enseignant'),
        'students': (Etudiant, 'Étudiant'),
    }
    if resource not in mapping:
        raise ValueError('Type de ressource inconnu.')
    model, label = mapping[resource]

    if action == 'delete':
        if resource in ('teachers', 'students'):
            raise ValueError("Désactivez le compte au lieu de supprimer un profil utilisateur.")
        instance = _admin_modele(model, identifiant, label)
        instance.delete()
        return {'message': f'{label} supprimé.'}

    if resource in ('teachers', 'students'):
        if creation:
            role = (get_user_model().ENSEIGNANT if resource == 'teachers'
                    else get_user_model().ETUDIANT)
            utilisateur = _admin_personne(corps, role)
            if resource == 'teachers':
                profil = Enseignant(utilisateur=utilisateur)
                profil.full_clean()
                profil.save()
            else:
                classe = _admin_modele(
                    Classe, _admin_entier(corps, 'class_id', 'classe'), 'Classe')
                matricule = _admin_texte(corps, 'matricule', 'matricule')
                profil = Etudiant(
                    utilisateur=utilisateur, classe=classe, matricule=matricule)
                profil.full_clean()
                profil.save()
            return {'message': f'Compte {label.lower()} créé.', 'id': profil.pk}

        profil = _admin_modele(model, identifiant, label)
        role = (get_user_model().ENSEIGNANT if resource == 'teachers'
                else get_user_model().ETUDIANT)
        utilisateur = _admin_personne(corps, role, profil)
        if resource == 'students':
            profil.classe = _admin_modele(
                Classe, _admin_entier(corps, 'class_id', 'classe'), 'Classe')
            profil.matricule = _admin_texte(corps, 'matricule', 'matricule')
            profil.full_clean()
            profil.save()
        return {'message': 'Compte mis à jour.', 'id': profil.pk,
                'active': utilisateur.is_active}

    instance = None if creation else _admin_modele(model, identifiant, label)
    if resource == 'programs':
        instance = instance or Filiere()
        instance.nom = _admin_texte(corps, 'name', 'nom')
    elif resource == 'classes':
        instance = instance or Classe()
        instance.nom = _admin_texte(corps, 'name', 'nom')
        instance.filiere = _admin_modele(
            Filiere, _admin_entier(corps, 'program_id', 'filière'), 'Filière')
        instance.effectif = _admin_entier(corps, 'headcount', 'effectif', False)
    elif resource == 'periods':
        instance = instance or Periode()
        instance.libelle = _admin_texte(corps, 'label', 'libellé')
        instance.annee_universitaire = _admin_texte(
            corps, 'academic_year', 'année universitaire')
        instance.date_debut = _admin_date(corps, 'start_date', 'date de début')
        instance.date_fin = _admin_date(corps, 'end_date', 'date de fin')
        if instance.date_fin < instance.date_debut:
            raise ValueError('La date de fin doit être postérieure au début.')
    elif resource == 'subjects':
        instance = instance or Matiere()
        instance.intitule = _admin_texte(corps, 'title', 'intitulé')
        instance.coefficient = _admin_decimal(corps, 'coefficient', 'coefficient')
        instance.classe = _admin_modele(
            Classe, _admin_entier(corps, 'class_id', 'classe'), 'Classe')
        instance.periode = _admin_modele(
            Periode, _admin_entier(corps, 'period_id', 'période'), 'Période')
    elif resource == 'assignments':
        enseignant = _admin_modele(
            Enseignant, _admin_entier(corps, 'teacher_id', 'enseignant'), 'Enseignant')
        matiere = _admin_modele(
            Matiere, _admin_entier(corps, 'subject_id', 'matière'), 'Matière')
        instance = instance or Affectation()
        instance.enseignant = enseignant
        instance.matiere = matiere
    elif resource == 'evaluation_types':
        instance = instance or TypeEvaluation()
        instance.libelle = _admin_texte(corps, 'label', 'libellé')

    instance.full_clean()
    instance.save()
    return {'message': f'{label} enregistré.', 'id': instance.pk}


@mobile_api('admin')
def modifier_donnees_admin_mobile(request, resource):
    if request.method != 'POST':
        return _erreur('Méthode non autorisée.', 405)
    corps, erreur = _corps_json(request)
    if erreur:
        return erreur
    action = corps.get('action')
    donnees = corps.get('data', {})
    try:
        with transaction.atomic():
            resultat = _admin_modifier_ressource(resource, action, donnees)
    except ValueError as erreur:
        return _erreur(str(erreur), 400)
    except ValidationError as erreur:
        return _erreur(_admin_erreur_validation(erreur), 400)
    except ProtectedError:
        return _erreur(
            'Cette donnée est déjà utilisée et ne peut pas être supprimée.', 409)
    except IntegrityError:
        return _erreur(
            'Une donnée identique existe déjà ou cette opération est incompatible.', 409)
    return JsonResponse(resultat)
