"""Calcul des moyennes (règles RG-05, RG-06, RG-08). Seules les évaluations publiées comptent.

- chaque note est ramenée sur 20 : valeur / barème x 20 ;
- une absence justifiée est exclue du calcul ;
- une absence injustifiée compte pour zéro ;
- la moyenne générale utilise les moyennes de matière non arrondies ; seul le résultat final est arrondi.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Count

from scolarite.models import Matiere

from .models import Evaluation, Note


def arrondir(valeur):
    return None if valeur is None else valeur.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _moyenne_matiere_exacte(etudiant, matiere):
    notes = (Note.objects.filter(etudiant=etudiant, evaluation__matiere=matiere, evaluation__statut=Evaluation.PUBLIE)
             .exclude(absence=Note.JUSTIFIEE).select_related('evaluation'))
    total = coefficients = Decimal(0)
    for note in notes:
        if note.absence == Note.INJUSTIFIEE:
            sur_20 = Decimal(0)
        elif note.absence == Note.AUCUNE and note.valeur is not None:
            sur_20 = note.valeur / note.evaluation.bareme * 20
        else:
            continue
        total += sur_20 * note.evaluation.coefficient
        coefficients += note.evaluation.coefficient
    return total / coefficients if coefficients else None


def moyennes_classe(classe, periode=None):
    """{id étudiant: moyenne générale arrondie ou None} pour toute la classe, en une seule requête de notes.
    Mêmes règles que moyenne_generale (testé : les deux donnent toujours le même résultat)."""
    matieres = Matiere.objects.filter(classe=classe)
    if periode is not None:
        matieres = matieres.filter(periode=periode)
    matieres = list(matieres)
    coefficient_matiere = {m.pk: m.coefficient for m in matieres}
    notes = (Note.objects.filter(evaluation__matiere__in=matieres, evaluation__statut=Evaluation.PUBLIE,
                                 etudiant__classe=classe)
             .exclude(absence=Note.JUSTIFIEE).select_related('evaluation'))
    cumuls = {}  # (étudiant, matière) -> [total pondéré, somme des coefficients]
    for note in notes:
        if note.absence == Note.INJUSTIFIEE:
            sur_20 = Decimal(0)
        elif note.absence == Note.AUCUNE and note.valeur is not None:
            sur_20 = note.valeur / note.evaluation.bareme * 20
        else:
            continue
        cumul = cumuls.setdefault((note.etudiant_id, note.evaluation.matiere_id), [Decimal(0), Decimal(0)])
        cumul[0] += sur_20 * note.evaluation.coefficient
        cumul[1] += note.evaluation.coefficient
    totaux = {}  # étudiant -> [total pondéré, somme des coefficients de matière]
    for (etudiant_id, matiere_id), (total, coefficients) in cumuls.items():
        t = totaux.setdefault(etudiant_id, [Decimal(0), Decimal(0)])
        t[0] += total / coefficients * coefficient_matiere[matiere_id]
        t[1] += coefficient_matiere[matiere_id]
    from scolarite.models import Etudiant
    return {pk: (arrondir(totaux[pk][0] / totaux[pk][1]) if pk in totaux else None)
            for pk in Etudiant.objects.filter(classe=classe).values_list('pk', flat=True)}


def rang(etudiant, periode=None):
    """Rang dans la classe d'après la moyenne générale arrondie (celle qui est affichée).
    Les ex æquo partagent le même rang (1, 2, 2, 4). None tant que l'étudiant n'a aucune moyenne."""
    moyennes = moyennes_classe(etudiant.classe, periode)
    mienne = moyennes.get(etudiant.pk)
    if mienne is None:
        return None
    classes = [m for m in moyennes.values() if m is not None]
    return {'rang': 1 + sum(1 for m in classes if m > mienne), 'ex_aequo': classes.count(mienne) > 1,
            'classes': len(classes)}


def moyenne_matiere(etudiant, matiere):
    return arrondir(_moyenne_matiere_exacte(etudiant, matiere))


def moyenne_generale(etudiant, periode=None):
    matieres = Matiere.objects.filter(classe=etudiant.classe)
    if periode is not None:
        matieres = matieres.filter(periode=periode)
    total = coefficients = Decimal(0)
    for matiere in matieres:
        moyenne = _moyenne_matiere_exacte(etudiant, matiere)
        if moyenne is not None:
            total += moyenne * matiere.coefficient
            coefficients += matiere.coefficient
    return arrondir(total / coefficients) if coefficients else None


def etat_matiere(nb_evaluations, nb_publiees):
    """attente : rien de publié ; provisoire : une partie seulement ; complete : toutes les évaluations existantes sont publiées."""
    if nb_publiees == 0:
        return 'attente'
    return 'complete' if nb_publiees == nb_evaluations else 'provisoire'


def releve(etudiant, periode=None):
    """Données du relevé : une ligne par matière. La moyenne est None tant que rien n'est publié.
    `etat` dit à l'étudiant si la moyenne est complète ou provisoire, sans jamais révéler une note non publiée."""
    matieres = Matiere.objects.filter(classe=etudiant.classe)
    if periode is not None:
        matieres = matieres.filter(periode=periode)
    matieres = list(matieres)
    evaluations, publiees = {}, {}
    for ligne in Evaluation.objects.filter(matiere__in=matieres).values('matiere_id', 'statut').annotate(n=Count('id')):
        evaluations[ligne['matiere_id']] = evaluations.get(ligne['matiere_id'], 0) + ligne['n']
        if ligne['statut'] == Evaluation.PUBLIE:
            publiees[ligne['matiere_id']] = ligne['n']
    lignes = []
    for m in matieres:
        total, pub = evaluations.get(m.pk, 0), publiees.get(m.pk, 0)
        lignes.append({'matiere': m, 'coefficient': m.coefficient, 'moyenne': moyenne_matiere(etudiant, m),
                       'nb_evaluations': total, 'nb_publiees': pub, 'etat': etat_matiere(total, pub)})
    return {'lignes': lignes, 'moyenne_generale': moyenne_generale(etudiant, periode)}
