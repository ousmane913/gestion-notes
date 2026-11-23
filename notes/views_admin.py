"""Espace administration : validation, publication, décision sur les absences, journal, référentiels."""
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from comptes.permissions import role_requis
from scolarite.models import Classe, Etudiant, Filiere, Matiere, Periode

from . import services
from .models import Evaluation, Journal, Note, TypeEvaluation
from .services import ErreurMetier
from .views import _texte

MENU_ADMIN = [('Validation des notes', 'espace_admin', 'validation'),
              ('Référentiels', 'admin_referentiels', 'referentiels'),
              ('Journal', 'admin_journal', 'journal'),
              ('Utilisateurs', 'admin:comptes_utilisateur_changelist', 'utilisateurs')]


def _contexte(actif, **extra):
    return {'theme': 'theme-adm', 'role_label': 'Administration', 'menu': MENU_ADMIN, 'actif': actif, **extra}


@role_requis('admin')
def espace_admin(request):
    evaluations = (Evaluation.objects.select_related('matiere__classe', 'type_evaluation')
                   .annotate(a_statuer=Count('notes', filter=Q(notes__absence=Note.A_STATUER)))
                   .order_by('-date_evaluation'))
    compte = {s: sum(1 for e in evaluations if e.statut == s) for s, _ in Evaluation.STATUTS}
    return render(request, 'administration/validation.html',
                  _contexte('validation', evaluations=evaluations, compte=compte))


ACTIONS_EVALUATION = {
    'valider': ('Évaluation validée.', lambda ev, u, p: services.valider(ev, u)),
    'publier': ('Évaluation publiée : les étudiants voient leurs notes.', lambda ev, u, p: services.publier(ev, u)),
    'depublier': ('Évaluation dépubliée.', lambda ev, u, p: services.depublier(ev, u)),
    'renvoyer': ('Évaluation renvoyée à l’enseignant.',
                 lambda ev, u, p: services.renvoyer(ev, u, p.get('motif', ''))),
}


def _appliquer(request, evaluation):
    action = request.POST.get('action')
    if action in ACTIONS_EVALUATION:
        succes, appel = ACTIONS_EVALUATION[action]
        appel(evaluation, request.user, request.POST)
        return succes
    note = get_object_or_404(Note, pk=request.POST.get('note'), evaluation=evaluation)
    if action == 'absence':
        services.trancher_absence(note, request.POST.get('decision'), request.user)
        return 'Décision enregistrée.'
    if action == 'corriger':
        services.corriger_note(note, request.POST.get('valeur', '').replace(',', '.'), request.user)
        return 'Note corrigée et journalisée.'
    raise ErreurMetier('Action inconnue.')


@role_requis('admin')
def evaluation_admin(request, pk):
    evaluation = get_object_or_404(Evaluation.objects.select_related('matiere__classe', 'type_evaluation'), pk=pk)
    if request.method == 'POST':
        try:
            messages.success(request, _appliquer(request, evaluation))
        except ErreurMetier as erreur:
            messages.error(request, str(erreur))
        return redirect('evaluation_admin', pk=pk)
    notes = {n.etudiant_id: n for n in evaluation.notes.all()}
    lignes = [{'etudiant': e, 'note': notes.get(e.pk), 'valeur': _texte(notes[e.pk].valeur) if e.pk in notes else ''}
              for e in Etudiant.objects.filter(classe=evaluation.matiere.classe).select_related('utilisateur')]
    a_statuer = sum(1 for n in notes.values() if n.absence == Note.A_STATUER)
    return render(request, 'administration/evaluation.html',
                  _contexte('validation', evaluation=evaluation, lignes=lignes, a_statuer=a_statuer))


LIBELLES = {'soumission': ('Soumission', 'soumis'), 'renvoi': ('Renvoi', 'injustifiee'),
            'validation': ('Validation', 'valide'), 'publication': ('Publication', 'publie'),
            'depublication': ('Dépublication', 'injustifiee'), 'absence_tranchee': ('Absence tranchée', 'justifiee'),
            'correction_note': ('Correction de note', 'soumis')}


@role_requis('admin')
def admin_journal(request):
    entrees = list(Journal.objects.select_related('utilisateur')[:200])
    evaluations = Evaluation.objects.select_related('matiere', 'type_evaluation').in_bulk(
        [e.cible_id for e in entrees if e.cible_type == 'evaluation'])
    notes = Note.objects.select_related('etudiant__utilisateur', 'evaluation__matiere', 'evaluation__type_evaluation').in_bulk(
        [e.cible_id for e in entrees if e.cible_type == 'note'])
    lignes = []
    for e in entrees:
        if e.cible_type == 'evaluation' and e.cible_id in evaluations:
            ev = evaluations[e.cible_id]
            cible = f'{ev.matiere.intitule}, {ev.type_evaluation}'
        elif e.cible_type == 'note' and e.cible_id in notes:
            n = notes[e.cible_id]
            cible = f'{n.etudiant.utilisateur}, {n.evaluation.matiere.intitule} ({n.evaluation.type_evaluation})'
        else:
            cible = f'{e.cible_type} n° {e.cible_id}'
        libelle, classe = LIBELLES.get(e.action, (e.action, ''))
        change = f'{e.ancienne_valeur} → {e.nouvelle_valeur}' if e.ancienne_valeur or e.nouvelle_valeur else ''
        lignes.append({'entree': e, 'libelle': libelle, 'classe': classe, 'cible': cible, 'change': change})
    return render(request, 'administration/journal.html', _contexte('journal', lignes=lignes))


def _onglets():
    """Onglet : (titre, requête, colonnes, fonction de ligne, application_modèle de l'admin Django)."""
    return {
        'filieres': ('Filières', Filiere.objects.all(), ['Nom'], lambda o: [o.nom], 'scolarite_filiere'),
        'classes': ('Classes', Classe.objects.select_related('filiere'), ['Nom', 'Filière', 'Effectif'],
                    lambda o: [o.nom, o.filiere, o.effectif or 'à renseigner'], 'scolarite_classe'),
        'matieres': ('Matières', Matiere.objects.select_related('classe', 'periode')
                     .prefetch_related('affectations__enseignant__utilisateur'),
                     ['Intitulé', 'Classe', 'Période', 'Coef.', 'Enseignant'],
                     lambda o: [o.intitule, o.classe, o.periode.libelle, _texte(o.coefficient),
                                ', '.join(str(a.enseignant) for a in o.affectations.all()) or '—'],
                     'scolarite_matiere'),
        'types': ('Types d’évaluation', TypeEvaluation.objects.all(), ['Libellé'], lambda o: [o.libelle],
                  'notes_typeevaluation'),
        'periodes': ('Périodes', Periode.objects.all(), ['Libellé', 'Année', 'Début', 'Fin'],
                     lambda o: [o.libelle, o.annee_universitaire, o.date_debut.strftime('%d/%m/%Y'),
                                o.date_fin.strftime('%d/%m/%Y')], 'scolarite_periode'),
    }


@role_requis('admin')
def admin_referentiels(request):
    onglets = _onglets()
    cle = request.GET.get('onglet') if request.GET.get('onglet') in onglets else 'matieres'
    titre, requete, colonnes, ligne, modele = onglets[cle]
    rows = [{'cellules': ligne(o), 'modifier': reverse(f'admin:{modele}_change', args=[o.pk])} for o in requete]
    return render(request, 'administration/referentiels.html', _contexte(
        'referentiels', onglets=[(k, v[0]) for k, v in onglets.items()], cle=cle, titre=titre,
        colonnes=colonnes, rows=rows, ajouter=reverse(f'admin:{modele}_add')))
