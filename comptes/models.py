from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from commun.models import Horodatage


class UtilisateurManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', Utilisateur.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class Utilisateur(Horodatage, AbstractUser):
    """Table `utilisateurs` : un seul modèle de compte, le rôle décide de l'espace."""
    ETUDIANT = 'etudiant'
    ENSEIGNANT = 'enseignant'
    ADMIN = 'admin'
    ROLES = [(ETUDIANT, 'Étudiant'), (ENSEIGNANT, 'Enseignant'), (ADMIN, 'Administrateur')]

    # Colonnes renommées pour coller au schéma SQL du dossier de conception.
    first_name = models.CharField('prénom', max_length=100, db_column='prenom')
    last_name = models.CharField('nom', max_length=100, db_column='nom')
    password = models.CharField('mot de passe', max_length=255, db_column='mot_de_passe')
    is_active = models.BooleanField('actif', default=True, db_column='actif')
    email = models.EmailField('e-mail', max_length=190, unique=True)
    role = models.CharField('rôle', max_length=10, choices=ROLES, default=ETUDIANT)

    REQUIRED_FIELDS = ['email', 'first_name', 'last_name']
    objects = UtilisateurManager()

    class Meta:
        db_table = 'utilisateurs'

    @property
    def est_admin(self):
        return self.role == self.ADMIN

    @property
    def est_enseignant(self):
        return self.role == self.ENSEIGNANT

    @property
    def est_etudiant(self):
        return self.role == self.ETUDIANT

    def __str__(self):
        return f'{self.first_name} {self.last_name}'.strip() or self.username
