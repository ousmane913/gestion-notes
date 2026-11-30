"""Espace enseignant : liste des évaluations, création, saisie des notes, soumission."""
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from comptes.permissions import role_requis
from scolarite.models import Etudiant, Matiere

from . import services
from .models import Evaluation, TypeEvaluation
from .services import ErreurMetier

MENU_ENSEIGNANT = [('Mes évaluations', 'espace_enseignant', 'liste'),
                   ('Nouvelle évaluation', 'evaluation_nouvelle', 'nouvelle')]


def _contexte(actif, utilisateur, **extra):
    return {
        'theme': 'theme-ens',
        'role_label': 'Espace enseignant',
        'nom_enseignant': utilisateur.get_full_name() or utilisateur.get_username(),
        'menu': MENU_ENSEIGNANT,
        'actif': actif,
        **extra,
    }


def _evaluations_de(utilisateur):
    return Evaluation.objects.filter(matiere__affectations__enseignant__utilisateur=utilisateur)


class EvaluationForm(forms.Form):
    matiere = forms.ModelChoiceField(queryset=Matiere.objects.none(), label='Matière')
    type_evaluation = forms.ModelChoiceField(queryset=TypeEvaluation.objects.all(), label='Type d’évaluation')
    date_evaluation = forms.DateField(label='Date', widget=forms.DateInput(attrs={'type': 'date'}))
    bareme = forms.ChoiceField(label='Barème', choices=[('10', 'Sur 10'), ('20', 'Sur 20')], initial='20')
    coefficient = forms.DecimalField(label='Coefficient', max_digits=4, decimal_places=2,
                                     min_value=Decimal('0.01'), initial=1)

    def __init__(self, *args, utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['matiere'].queryset = (Matiere.objects.filter(affectations__enseignant__utilisateur=utilisateur)
                                           .select_related('classe'))


def _texte(valeur):
    """12.50 -> « 12,5 » ; 15.00 -> « 15 »."""
    return '' if valeur is None else format(valeur.normalize(), 'f').replace('.', ',')


@role_requis('enseignant')
def espace_enseignant(request):
    evaluations = (_evaluations_de(request.user).select_related('matiere__classe', 'type_evaluation')
                   .order_by('-date_evaluation'))
    return render(request, 'enseignant/liste.html',
                  _contexte('liste', request.user, evaluations=evaluations))


@role_requis('enseignant')
def evaluation_nouvelle(request):
    form = EvaluationForm(request.POST or None, utilisateur=request.user)
    if request.method == 'POST' and form.is_valid():
        try:
            evaluation = services.creer_evaluation(request.user, **form.cleaned_data)
        except ErreurMetier as erreur:
            form.add_error(None, str(erreur))
        else:
            messages.success(request, 'Évaluation créée. Vous pouvez saisir les notes.')
            return redirect('evaluation_saisie', pk=evaluation.pk)
    return render(request, 'enseignant/nouvelle.html',
                  _contexte('nouvelle', request.user, form=form))


@role_requis('enseignant')
def evaluation_saisie(request, pk):
    evaluation = get_object_or_404(
        _evaluations_de(request.user).select_related('matiere__classe', 'type_evaluation'), pk=pk)
    etudiants = list(Etudiant.objects.filter(classe=evaluation.matiere.classe).select_related('utilisateur'))
    notes = {n.etudiant_id: n for n in evaluation.notes.all()}
    modifiable = evaluation.statut == Evaluation.BROUILLON
    saisie = None  # valeurs tapées, conservées si une erreur survient

    if request.method == 'POST' and modifiable:
        saisie = {e.pk: (request.POST.get(f'note_{e.pk}', '').strip(),
                         request.POST.get(f'presence_{e.pk}') == 'absent') for e in etudiants}
        try:
            with transaction.atomic():  # tout ou rien : une erreur n'enregistre aucune note
                for e in etudiants:
                    brut, absent = saisie[e.pk]
                    try:
                        services.saisir_note(evaluation, e, request.user,
                                             valeur=brut.replace(',', '.') or None, absent=absent)
                    except ErreurMetier as erreur:
                        raise ErreurMetier(f'{e.utilisateur} : {erreur}')
                if 'soumettre' in request.POST:
                    services.soumettre(evaluation, request.user)
        except ErreurMetier as erreur:
            messages.error(request, str(erreur))
        else:
            if 'soumettre' in request.POST:
                messages.success(request, 'Notes soumises à l’administration.')
                return redirect('espace_enseignant')
            messages.success(request, 'Brouillon enregistré.')
            return redirect('evaluation_saisie', pk=pk)

    lignes = []
    for e in etudiants:
        note = notes.get(e.pk)
        if saisie is not None:
            valeur, absent = saisie[e.pk]
        else:
            valeur = _texte(note.valeur) if note else ''
            absent = bool(note) and note.absence != 'aucune'
        lignes.append({'etudiant': e, 'valeur': valeur, 'absent': absent, 'note': note})
    return render(request, 'enseignant/saisie.html',
                  _contexte('liste', request.user, evaluation=evaluation,
                            lignes=lignes, modifiable=modifiable))
