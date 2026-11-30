# Gestion des notes

Application de gestion scolaire composée d’un site web Django, d’une API JSON
authentifiée et d’une application Flutter pour Android et iOS. Elle permet à
l’administration de gérer les données scolaires et le cycle de publication,
aux enseignants de saisir les évaluations et aux étudiants de consulter leurs
résultats.

## Accès à la démo

- Site web : <https://gestion-notes-3hkd.onrender.com/>
- API mobile : <https://gestion-notes-3hkd.onrender.com/api/mobile/>
- APK Android de la démo : [télécharger la dernière release GitHub](https://github.com/ousmane913/gestion-notes/releases/latest)
- Version Android documentée : `v1.0.0-demo.5`

Le service de démonstration peut être mis en veille par l’hébergeur. Son premier
chargement après une période d’inactivité peut donc prendre un peu de temps.

## Fonctionnalités

### Administration

- Gérer les périodes universitaires, les filières, les classes, les effectifs,
  les matières, leurs coefficients et les types d’évaluation.
- Créer et modifier les comptes des enseignants et des étudiants, rattacher un
  étudiant à sa classe et activer ou désactiver les comptes.
- Affecter un enseignant à une matière (et ainsi à sa classe et sa période).
- Voir les évaluations et leur état : brouillon, soumise, validée ou publiée.
- Examiner les notes, décider si une absence est justifiée ou injustifiée,
  renvoyer une évaluation à l’enseignant avec un motif, valider, publier ou
  dépublier les notes.
- Corriger une note déjà publiée. Les actions importantes sur les évaluations
  et les notes sont inscrites dans le journal.

Sur le site web, les onglets **Référentiels** ouvrent les formulaires
d’administration Django pour créer ou modifier les filières, classes,
périodes, matières et types d’évaluation. La gestion des utilisateurs et des
affectations est également accessible dans le back-office Django
(`/admin/`). Dans l’application mobile, l’onglet **Données** fournit directement
les formulaires de gestion pour ces ressources, les enseignants, les
étudiants et les affectations.

### Enseignants

- Voir uniquement les évaluations des matières qui leur sont affectées.
- Créer une évaluation en choisissant la matière, le type, la date, un barème
  de 10 ou 20 et un coefficient positif.
- Saisir ou modifier le brouillon des notes des étudiants de la classe,
  indiquer les absences et soumettre l’évaluation à l’administration lorsque
  toutes les notes ou absences sont renseignées.
- Consulter le motif d’un éventuel renvoi et corriger le brouillon avant de le
  soumettre à nouveau.
- Voir leur nom en haut de l’espace enseignant sur le site web.

### Étudiants

- Consulter leur relevé et choisir une période.
- Voir les moyennes par matière, la moyenne générale et le détail des notes
  déjà publiées.
- Voir si la moyenne d’une matière est en attente, provisoire ou complète.
- Consulter leur rang si l’effectif de la classe est renseigné. Les ex æquo
  partagent le même rang ; le rang reste provisoire tant que toutes les
  évaluations ne sont pas publiées.
- Imprimer le relevé ou l’enregistrer en PDF depuis le site web.

Un étudiant ne peut voir que ses propres résultats publiés ; l’application ne
révèle pas les notes des autres étudiants.

### Application mobile et API

L’application Flutter reprend les espaces étudiant, enseignant et
administrateur. L’administration dispose de trois onglets : **Validations**,
**Données** et **Journal**. La connexion utilise un jeton à durée limitée,
conservé dans le stockage sécurisé de l’appareil. Les autorisations sont
vérifiées côté serveur par rôle, pas seulement masquées dans l’interface.

Les principales routes de l’API, préfixées par `/api/mobile/`, sont :

- `auth/login/` et `auth/me/` : connexion et profil du compte ;
- `student/report/` : relevé de l’étudiant connecté ;
- `teacher/options/` et `teacher/evaluations/` : options, liste, création et
  saisie des évaluations affectées à l’enseignant connecté ;
- `admin/evaluations/`, `admin/journal/` et `admin/data/` : validations,
  journal et gestion des données réservés à l’administration.

## Parcours de mise en service scolaire

Pour préparer une classe à la saisie des notes, l’administrateur suit cet
ordre :

1. Créer une **période** avec son année universitaire et ses dates.
2. Créer la **filière**, puis la **classe** qui lui est rattachée. Renseigner
   l’effectif déclaré si le rang doit être affiché.
3. Créer les comptes des **enseignants** et des **étudiants**. Chaque étudiant
   doit avoir un matricule unique et être rattaché à une classe.
4. Créer les **matières** en leur associant une classe, une période et un
   coefficient positif.
5. Affecter chaque **enseignant** aux matières qu’il doit enseigner.
6. Créer les **types d’évaluation** nécessaires (par exemple devoir, TP,
   examen ou projet).
7. L’enseignant crée l’évaluation, saisit les notes et les absences, puis la
   soumet.
8. L’administration statue sur chaque absence : une absence justifiée est
   exclue du calcul ; une absence injustifiée compte pour zéro. Elle peut
   ensuite renvoyer l’évaluation avec un motif ou la valider.
9. Après validation, l’administration publie les notes. Elles deviennent alors
   visibles sur le relevé de l’étudiant.

La création d’une classe ne crée pas automatiquement ses matières ni les
affectations des enseignants : ces étapes doivent être réalisées séparément.

## Règles de calcul et de publication

- Seules les évaluations **publiées** sont prises en compte et visibles sur le
  relevé.
- Chaque note est convertie sur 20 (`note / barème × 20`).
- La moyenne d’une matière est pondérée par les coefficients des évaluations ;
  la moyenne générale est ensuite pondérée par les coefficients des matières
  qui ont des résultats publiés.
- Une absence justifiée est exclue du calcul ; une absence injustifiée vaut
  zéro. Une absence « à statuer » doit être décidée par l’administration avant
  validation.
- Les notes sont arrondies à deux décimales pour l’affichage. Une matière est
  « en attente » si rien n’y est publié, « provisoire » si seule une partie de
  ses évaluations est publiée, et « complète » si toutes le sont.
- Une évaluation soumise ne peut être validée tant qu’il reste des absences à
  statuer. La publication ne peut se faire qu’après validation.

Avec les données de démonstration et un effectif de classe de 5, les moyennes
générales attendues sont :

| Matricule | Moyenne générale /20 | Rang |
|---|---:|---:|
| `21INF003` | 16,38 | 1er |
| `21INF001` | 14,13 | 2e |
| `21INF005` | 13,50 | 3e |
| `21INF002` | 12,19 | 4e |
| `21INF004` | 9,75 | 5e |

## Comptes de démonstration

Après avoir chargé les données d’exemple (voir la configuration locale), les
comptes ont tous le mot de passe `motdepasse123` :

| Rôle | Identifiant | Données visibles |
|---|---|---|
| Administrateur | `admin` | Gestion et validation |
| Enseignant A | `ensa` | Java, Intelligence artificielle |
| Enseignant B | `ensb` | Probabilités, Statistiques |
| Étudiant | `21INF001` à `21INF005` | Relevé individuel |

Ces comptes et mots de passe sont réservés aux essais. Ne les utilisez pas en
production et ne chargez jamais le jeu de démonstration dans une base contenant
des données réelles.

## Installation locale du site web

### Prérequis

- Python 3.10 ou plus récent ;
- MySQL 8 pour une installation MySQL, ou SQLite pour un essai local rapide ;
- Flutter avec Dart 3.14.0 ou plus récent pour lancer l’application mobile.

Toutes les commandes Python ci-dessous sont à exécuter depuis la racine du
dépôt, où se trouvent `manage.py` et `requirements.txt`.

### 1. Créer l’environnement et installer les dépendances

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell bloque l’activation du script, autorisez-la uniquement pour la
fenêtre courante puis recommencez :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
venv\Scripts\Activate.ps1
```

### 2. Configurer la base et les variables d’environnement

Copiez le modèle, puis modifiez `.env` (ce fichier ne doit pas être ajouté à
Git) :

```powershell
Copy-Item .env.example .env
```

Pour MySQL, créez la base et renseignez `DB_NAME`, `DB_USER`, `DB_PASSWORD`,
`DB_HOST` et `DB_PORT` :

```sql
CREATE DATABASE gestion_notes
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

Pour une base SQLite locale, mettez `DB_ENGINE=sqlite` dans `.env`. Si
`DATABASE_URL` est définie, elle est prioritaire sur `DB_ENGINE` et les
paramètres `DB_*`.

### 3. Créer le schéma et choisir un mode de démarrage

```powershell
python manage.py migrate
```

Pour essayer le projet avec ses données et comptes d’exemple :

```powershell
python manage.py charger_donnees_test
```

Pour démarrer avec vos propres données, créez plutôt le premier administrateur
et ne lancez pas la commande de données de test :

```powershell
python manage.py createsuperuser
```

Lancez ensuite le serveur local :

```powershell
python manage.py runserver
```

Ouvrez <http://127.0.0.1:8000/>. La page de connexion redirige chaque compte
vers l’espace correspondant à son rôle. Le back-office Django est disponible
sur <http://127.0.0.1:8000/admin/>.

## Lancer l’application Flutter en local

Depuis `mobile_app/` :

```powershell
flutter pub get
flutter run
```

L’URL API par défaut (`http://10.0.2.2:8000/api/mobile`) est destinée à
l’émulateur Android. Pour tester avec un téléphone sur le même réseau Wi-Fi :

1. Lancez Django sur toutes les interfaces réseau :

   ```powershell
   python manage.py runserver 0.0.0.0:8000
   ```

2. Ajoutez l’adresse IP locale de l’ordinateur à `ALLOWED_HOSTS` dans `.env`.
3. Lancez l’application en remplaçant `ADRESSE_IPV4_DU_PC` par cette adresse :

   ```powershell
   flutter run --dart-define=API_BASE_URL=http://ADRESSE_IPV4_DU_PC:8000/api/mobile
   ```

Le HTTP non chiffré est destiné aux essais locaux. Une application distribuée
doit communiquer avec une API en HTTPS.

## Tests et contrôles

Avec la base locale configurée dans `.env` :

```powershell
python manage.py check
python manage.py test
```

Les tests Django couvrent les calculs, les droits par rôle, le cycle de
validation/publication, la saisie web et les routes de l’API mobile. Pour les
tests Flutter, depuis `mobile_app/` :

```powershell
flutter analyze
flutter test
```

## Déploiement web et API sur Render

Le dépôt contient `build.sh`, qui installe les dépendances, collecte les
fichiers statiques et applique les migrations. Dans le service Web Render,
configurez :

- **Build command** : `bash build.sh`
- **Start command** :

  ```sh
  gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
  ```

- Une base PostgreSQL Render reliée au service, puis ses variables :
  `DATABASE_URL`, `SECRET_KEY`, `DEBUG=0`, `ALLOWED_HOSTS`,
  `CSRF_TRUSTED_ORIGINS` et `SECURE_SSL_REDIRECT=1`.

`ALLOWED_HOSTS` doit contenir le domaine du service sans protocole ;
`CSRF_TRUSTED_ORIGINS` doit contenir son origine HTTPS complète. Ne publiez
jamais les valeurs secrètes dans Git. Une fois le service relié à la branche
`main`, chaque push déclenche le déploiement automatique si cette option est
activée dans Render. Consultez les journaux Render pour confirmer la réussite
des migrations et du démarrage.

N’utilisez que des données fictives sur une base de démonstration. Les limites
et la conservation des données des offres Render pouvant évoluer, vérifiez les
conditions actuelles de votre base et prévoyez des sauvegardes pour tout usage
important.

## Construire et publier une mise à jour Android

Les étapes détaillées de création de la clé de signature pour Google Play sont
dans [`mobile_app/README.md`](mobile_app/README.md). Gardez le keystore et ses
mots de passe en lieu sûr ; ne les ajoutez jamais au dépôt. L’identifiant
Android `ci.gestionnotes.gestion_notes_mobile` doit rester stable.

1. Incrémentez la version et le numéro de build dans
   `mobile_app/pubspec.yaml`.
2. Depuis `mobile_app/`, construisez l’APK de production en pointant vers
   l’API HTTPS déployée :

   ```powershell
   flutter build apk --release `
     --dart-define=API_BASE_URL=https://gestion-notes-3hkd.onrender.com/api/mobile
   ```

3. L’APK est générée dans
   `mobile_app/build/app/outputs/flutter-apk/app-release.apk`.
4. Créez une release GitHub correspondant à la version et joignez cette APK.
   Pour installer la mise à jour, téléchargez-la sur Android puis ouvrez le
   fichier pour lancer l’installation.

La version de démo GitHub et une version Google Play peuvent utiliser des clés
de signature différentes. Android peut alors demander de désinstaller la
version précédente avant d’installer l’autre variante ; les données
enregistrées sur le serveur ne sont pas supprimées.

## Structure du dépôt

- `config/` : configuration Django et routes principales ;
- `comptes/` : modèle de compte, connexion, redirection et permissions par rôle ;
- `scolarite/` : périodes, filières, classes, matières, enseignants,
  étudiants et affectations ;
- `notes/` : évaluations, notes, journal, calculs, logique métier et API mobile ;
- `templates/` et `static/` : pages HTML, styles et scripts du site web ;
- `mobile_app/` : application Flutter et configuration Android/iOS ;
- `requirements.txt` : dépendances Python ;
- `build.sh` : préparation et migrations lors du déploiement Render ;
- `.env.example` : modèle de configuration locale sans secrets.

## Dépannage

- **`Access denied for user`** : vérifiez les paramètres MySQL dans `.env`.
- **`Unknown database 'gestion_notes'`** : créez la base puis relancez
  `python manage.py migrate`.
- **Connexion MySQL refusée** : vérifiez que le service MySQL fonctionne et
  que `DB_HOST` et `DB_PORT` sont corrects ; vous pouvez utiliser SQLite pour
  un essai local.
- **Compte de test incapable de se connecter** : vérifiez que
  `python manage.py charger_donnees_test` a été exécutée.
- **Téléphone incapable de joindre l’API locale** : vérifiez l’IP du PC,
  `ALLOWED_HOSTS`, le pare-feu et que le téléphone et le PC utilisent le même
  réseau.
- **Rang absent** : l’administration doit renseigner un effectif de classe
  valide.
- **Nouvelles notes invisibles** : elles ne s’affichent à l’étudiant qu’après
  soumission, validation puis publication par l’administration.
- **Migration liée au modèle utilisateur** : ne changez pas `AUTH_USER_MODEL`
  après la création des premières migrations sans plan de migration de base.
