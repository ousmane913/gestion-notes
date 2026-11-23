from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

ESPACES = {'etudiant': 'espace_etudiant', 'enseignant': 'espace_enseignant', 'admin': 'espace_admin'}


@login_required
def accueil(request):
    """Redirige chaque utilisateur vers l'espace de son rôle."""
    return redirect(ESPACES[request.user.role])
