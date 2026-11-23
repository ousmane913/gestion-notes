"""Espace étudiant : relevé de notes (uniquement les notes publiées, uniquement les siennes)."""
from collections import defaultdict

from django.shortcuts import render

from comptes.permissions import role_requis
from scolarite.models import Etudiant, Periode

from . import calculs
from .models import Evaluation, Note
from .views import _texte

MENU_ETUDIANT = [('Mon relevé', 'espace_etudiant', 'releve')]


def _contexte(**extra):
    return {'theme': 'theme-etu', 'role_label': 'Espace étudiant', 'menu': MENU_ETUDIANT, 'actif': 'releve', **extra}


def _ordinal(n):
    return '1er' if n == 1 else f'{n}e'


def _detail(note):
    evaluation = note.evaluation
    if note.absence == Note.JUSTIFIEE:
        valeur = 'Absent (justifié, exclu du calcul)'
    elif note.absence == Note.INJUSTIFIEE:
        valeur = 'Absent (injustifié, compte pour 0)'
    else:
        valeur = f'{_texte(note.valeur)} / {_texte(evaluation.bareme)}'
    return {'matiere': evaluation.matiere.intitule, 'type': evaluation.type_evaluation,
            'date': evaluation.date_evaluation, 'valeur': valeur, 'coefficient': evaluation.coefficient,
            'absence': note.absence != Note.AUCUNE}


@role_requis('etudiant')
def espace_etudiant(request):
    # Le profil vient toujours de l'utilisateur connecté : aucun identifiant n'est lu dans l'adresse.
    etudiant = Etudiant.objects.filter(utilisateur=request.user).select_related('classe').first()
    if etudiant is None:
        return render(request, 'etudiant/releve.html', _contexte(sans_profil=True))
    periodes = list(Periode.objects.filter(matieres__classe=etudiant.classe).distinct().order_by('-date_debut'))
    periode = next((p for p in periodes if str(p.pk) == request.GET.get('periode')), periodes[0] if periodes else None)
    releve = calculs.releve(etudiant, periode) if periode else {'lignes': [], 'moyenne_generale': None}
    notes = (Note.objects.filter(etudiant=etudiant, evaluation__statut=Evaluation.PUBLIE,
                                 evaluation__matiere__periode=periode)
             .select_related('evaluation__matiere', 'evaluation__type_evaluation')
             .order_by('evaluation__matiere__intitule', 'evaluation__date_evaluation')) if periode else []
    details = [_detail(n) for n in notes]
    tout_complet = bool(releve['lignes']) and all(l['etat'] == 'complete' for l in releve['lignes'])
    rang = calculs.rang(etudiant, periode) if periode else None
    rang_texte = None
    if rang and etudiant.classe.effectif:
        rang_texte = _ordinal(rang['rang']) + (' ex æquo' if rang['ex_aequo'] else '')
    publiees = sum(1 for ligne in releve['lignes'] if ligne['moyenne'] is not None)
    return render(request, 'etudiant/releve.html', _contexte(
        etudiant=etudiant, periodes=periodes, periode=periode, releve=releve, details=details,
        publiees=publiees, total=len(releve['lignes']), rang=rang, rang_texte=rang_texte, tout_complet=tout_complet,
        effectif=etudiant.classe.effectif))
