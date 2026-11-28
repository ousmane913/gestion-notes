# Gestion des notes : version Django

Projet de gestion des notes d'un établissement (enseignants, administration, étudiants).
Le projet inclut un site Django, une API mobile authentifiée, une application Flutter
pour Android/iOS, les modèles et migrations MySQL, et les espaces enseignant,
administration et étudiant.

## 1. Installation

Python 3.10 ou plus récent et MySQL 8 sont nécessaires. Ouvrez un terminal dans le dossier du projet.

### Créer l'environnement virtuel

    python -m venv venv

### Activer l'environnement virtuel

| Système | Commande |
|---|---|
| Windows, PowerShell | `venv\Scripts\Activate.ps1` |
| Windows, invite de commandes (cmd) | `venv\Scripts\activate.bat` |
| Linux ou macOS | `source venv/bin/activate` |

Si PowerShell refuse (« l'exécution de scripts est désactivée »), lancez d'abord, dans la même fenêtre :
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

Le terminal affiche `(venv)` au début de la ligne quand l'environnement est actif.
Pour le quitter : `deactivate`.

### Installer les dépendances

    pip install -r requirements.txt

## 2. Base de données

En local, MySQL est utilisé par défaut. Pour un essai rapide sans MySQL,
mettez `DB_ENGINE=sqlite` dans `.env`. En production, `DATABASE_URL` permet
d'utiliser une URL de connexion PostgreSQL ou MySQL hébergée.

Créez la base (adaptez l'utilisateur) :

    mysql -u root -p -e "CREATE DATABASE gestion_notes CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

Copiez le fichier de configuration puis renseignez `DB_USER` et `DB_PASSWORD` :

| Système | Commande |
|---|---|
| Windows | `copy .env.example .env` |
| Linux ou macOS | `cp .env.example .env` |

Le fichier `.env` ne doit jamais être publié (il est déjà dans `.gitignore`).
Pour PostgreSQL ou MySQL hébergé, renseignez `DATABASE_URL` avec l'URL de
connexion privée fournie par l'hébergeur. Lorsqu'elle est définie, elle prend
priorité sur `DB_ENGINE` et les paramètres `DB_*`.

### Configuration de sécurité

Pour le développement, `DEBUG=1` est accepté avec une clé locale automatique.

Avant toute mise en production :

1. Générez une clé unique :

       python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

2. Placez cette valeur dans `SECRET_KEY` du fichier `.env`.
3. Configurez `DEBUG=0`, `ALLOWED_HOSTS` avec les noms de domaine réels et
   `CSRF_TRUSTED_ORIGINS` avec les URL HTTPS autorisées.
4. Conservez `SECURE_SSL_REDIRECT=1` lorsque Django est directement servi derrière HTTPS.

## 3. Créer les tables et charger les données de test

    python manage.py migrate
    python manage.py charger_donnees_test
    python manage.py runserver

Ouvrez http://127.0.0.1:8000/ . Mot de passe de tous les comptes : `motdepasse123`.

| Rôle | Identifiant |
|---|---|
| Administrateur | `admin` |
| Enseignant A (Java, Intelligence artificielle) | `ensa` |
| Enseignant B (Probabilités, Statistiques) | `ensb` |
| Étudiants | `21INF001` à `21INF005` (le matricule sert d'identifiant) |

Le back-office Django est sur http://127.0.0.1:8000/admin/ (compte `admin`).

## 4. Tests

    python manage.py test

Avec MySQL, Django crée puis supprime une base `test_gestion_notes` : l'utilisateur MySQL doit avoir le droit de créer des bases.

## 5. Moyennes attendues avec le jeu de données (calculées à la main)

Règles : chaque note est ramenée sur 20 (valeur / barème x 20) ; seules les évaluations publiées comptent ;
une absence justifiée est exclue ; une absence injustifiée compte zéro ; la moyenne générale pondère les matières
(Java 3, Probabilités 2, Intelligence artificielle 3, Statistiques 2 non publiée donc ignorée) et n'arrondit qu'à la fin.

| Matricule | Étudiant | Moyenne en IA | Moyenne générale |
|---|---|---|---|
| 21INF001 | Kouassi Aya | 14,00 | 14,13 |
| 21INF002 | Traoré Ibrahim | 12,67 | 12,19 |
| 21INF003 | Koné Mariam | 16,67 | 16,38 |
| 21INF004 | Yao Kévin | 8,00 (devoir injustifié = 0) | 9,75 |
| 21INF005 | Bamba Fatou | 16,00 (examen justifié exclu) | 13,50 |

La version Laravel doit afficher exactement les mêmes valeurs avec le même jeu de données.

### Visibilité des notes et état d'une matière

Un étudiant ne voit une note qu'une fois son évaluation **publiée**. Sur le relevé, chaque matière porte un état :

- **En attente de publication** : aucune évaluation de la matière n'est publiée (pas de moyenne) ;
- **Moyenne provisoire** : une partie seulement des évaluations est publiée (ex. « 1 évaluation sur 2 publiée ») ;
- **Moyenne complète** : toutes les évaluations existantes de la matière sont publiées.

### Rang et effectif

- L'**effectif** est saisi par l'administration pour chaque classe (Référentiels, onglet Classes, « Modifier », champ Effectif).
  Il ne peut pas être inférieur au nombre d'étudiants déjà inscrits dans l'application.
- Le **rang** est calculé automatiquement d'après la moyenne générale arrondie (celle qui est affichée) : 1er, 2e, 3e...
  Les ex æquo partagent le même rang (1, 2, 2, 4). Un étudiant sans moyenne n'a pas de rang.
- Le rang n'est affiché que lorsque l'effectif est renseigné. Il est marqué « provisoire » tant que toutes les matières
  de l'étudiant ne sont pas publiées. L'étudiant voit son rang, jamais les moyennes des autres.

| Matricule | Moyenne générale | Rang (effectif 5) |
|---|---|---|
| 21INF003 | 16,38 | 1er |
| 21INF001 | 14,13 | 2e |
| 21INF005 | 13,50 | 3e |
| 21INF002 | 12,19 | 4e |
| 21INF004 | 9,75 | 5e |

## 6. Structure

- `config/` : réglages (MySQL, français, fuseau Africa/Abidjan) et routes.
- `comptes/` : modèle `Utilisateur` (rôles), connexion, redirection par rôle, contrôle d'accès côté serveur.
- `scolarite/` : périodes, filières, classes, étudiants, enseignants, matières, affectations.
- `notes/` : types d'évaluation, évaluations, notes, journal ; `services.py` (cycle de statuts) et `calculs.py` (moyennes).
- `templates/` : modèles HTML Django communs et propres à chaque espace.
- `static/` : feuilles CSS et scripts JavaScript du site web.
- `mobile_app/` : application Flutter Android/iOS, connectée au backend via `/api/mobile/`.
- Les noms de tables et de colonnes suivent le script SQL du dossier de conception.

## 7. Dépannage

- `Access denied for user` : vérifiez `DB_USER` et `DB_PASSWORD` dans `.env`.
- `Unknown database 'gestion_notes'` : la base n'est pas créée (étape 2).
- `Can't connect to MySQL server` : le service MySQL n'est pas démarré (XAMPP, WAMP ou service Windows).
- Ne changez pas `AUTH_USER_MODEL` après la première migration : il faudrait recréer la base.

## 8. Application Flutter

L'application mobile se trouve dans `mobile_app/`. Elle couvre les espaces étudiant (relevé),
enseignant (création et saisie) et administration (validation, publication et journal).

Pour un émulateur Android, l'URL API par défaut (`http://10.0.2.2:8000/api/mobile`) vise le PC hôte.
Ajoutez `10.0.2.2` à `ALLOWED_HOSTS` et lancez Django avec :

    python manage.py runserver 0.0.0.0:8000

Depuis `mobile_app/`, démarrez l'app :

    flutter pub get
    flutter run

Pour un téléphone connecté au même Wi-Fi, utilisez l'adresse IPv4 du PC :

    flutter run --dart-define=API_BASE_URL=http://ADRESSE_IPV4_DU_PC:8000/api/mobile

Ajoutez cette adresse à `ALLOWED_HOSTS` et autorisez le port 8000 sur le réseau privé si le
pare-feu le demande. Le trafic HTTP est autorisé uniquement pour la configuration Android de
debug ; une version publiée doit utiliser HTTPS.

## 9. Déployer une démo sur Render

Le site Django et l'API mobile peuvent être déployés ensemble. Le dépôt prend
en charge PostgreSQL via `DATABASE_URL` et peut être testé sur les offres
gratuites de Render :

1. Créez une base **PostgreSQL Free** et un service Web **Free** Render dans
   la même région. Reliez le service Web au dépôt GitHub et à la branche `main`.
2. Configurez la commande de build `bash build.sh` et la commande de démarrage :

       gunicorn config.wsgi:application --bind 0.0.0.0:$PORT

3. Dans les variables d'environnement du service Web, définissez :
   - `DATABASE_URL` : URL interne de la base PostgreSQL Render ;
   - `SECRET_KEY` : une clé Django secrète et unique ;
   - `DEBUG=0` ;
   - `SECURE_SSL_REDIRECT=1` ;
   - `ALLOWED_HOSTS` : le domaine public attribué au service Render ;
   - `CSRF_TRUSTED_ORIGINS` : l'origine HTTPS du domaine, par exemple
     `https://gestion-notes.onrender.com`.
4. Attendez la fin du déploiement et utilisez le domaine HTTPS généré par Render
   pour le site et l'API. Les données de démonstration peuvent être chargées
   depuis un poste local avec l'URL externe de la base dans `DATABASE_URL`.

Cette configuration gratuite est réservée aux essais : le service Web s'endort
après une période d'inactivité, et la base gratuite expire après 30 jours.
Render ne fournit pas de sauvegardes sur ce forfait; après expiration, la base
est récupérable pendant 14 jours uniquement en passant à un forfait payant,
puis elle est supprimée. Utilisez exclusivement des données fictives et
n'exécutez pas `charger_donnees_test` sur une base contenant des données réelles.
Pour continuer le test après 30 jours, migrez vers un hébergement payant avant
l'expiration.

La compilation de l'APK devra utiliser l'URL publique HTTPS :

    flutter build apk --release --dart-define=API_BASE_URL=https://VOTRE-DOMAINE/api/mobile

L'APK debug ne doit pas être distribuée comme version publiée. Une publication
Play Store nécessite également une signature Android de production.
