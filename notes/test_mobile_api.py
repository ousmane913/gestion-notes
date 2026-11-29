import json
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur
from notes.models import Evaluation, Note
from scolarite.models import Affectation, Classe, Enseignant, Etudiant, Filiere


class MobileApiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('charger_donnees_test', stdout=StringIO())
        cls.admin = Utilisateur.objects.get(username='admin')
        cls.enseignant = Utilisateur.objects.get(username='ensb')
        cls.etudiant = Utilisateur.objects.get(username='21INF001')

    def connecter(self, username, password='motdepasse123'):
        response = self.client.post(
            '/api/mobile/auth/login/',
            data=json.dumps({'username': username, 'password': password}),
            content_type='application/json',
        )
        return response

    def entete_auth(self, username):
        response = self.connecter(username)
        self.assertEqual(response.status_code, 200)
        return {'HTTP_AUTHORIZATION': f"Bearer {response.json()['token']}"}

    def test_authentification_et_rapport_etudiant_limite_a_son_profil(self):
        invalide = self.connecter('21INF001', 'mauvais-mot-de-passe')
        self.assertEqual(invalide.status_code, 401)

        entete = self.entete_auth('21INF001')
        response = self.client.get('/api/mobile/student/report/', **entete)

        self.assertEqual(response.status_code, 200)
        releve = response.json()
        self.assertEqual(releve['student']['matricule'], '21INF001')
        self.assertEqual(releve['general_average'], '14.13')
        self.assertEqual(len(releve['subjects']), 4)
        self.assertTrue(all('student_name' not in ligne for ligne in releve['details']))

    def test_les_roles_ne_peuvent_pas_acceder_aux_routes_des_autres(self):
        etudiant = self.entete_auth('21INF001')
        enseignant = self.entete_auth('ensa')

        self.assertEqual(
            self.client.get('/api/mobile/admin/evaluations/', **etudiant).status_code, 403)
        self.assertEqual(
            self.client.get('/api/mobile/student/report/', **enseignant).status_code, 403)
        self.assertEqual(
            self.client.get('/api/mobile/student/report/').status_code, 401)

    def test_soumission_invalide_annule_toutes_les_notes_du_brouillon(self):
        entete = self.entete_auth('ensb')
        evaluation = Evaluation.objects.get(
            matiere__intitule='Statistiques', statut=Evaluation.BROUILLON)
        etudiant = Etudiant.objects.get(matricule='21INF001')

        response = self.client.post(
            f'/api/mobile/teacher/evaluations/{evaluation.pk}/',
            data=json.dumps({
                'submit': True,
                'notes': [{'student_id': etudiant.pk, 'value': '12', 'absent': False}],
            }),
            content_type='application/json',
            **entete,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Note.objects.filter(evaluation=evaluation).count(), 0)
        evaluation.refresh_from_db()
        self.assertEqual(evaluation.statut, Evaluation.BROUILLON)

    def test_l_administration_peut_lister_les_evaluations(self):
        entete = self.entete_auth('admin')

        response = self.client.get('/api/mobile/admin/evaluations/', **entete)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['evaluations']), 7)
        self.assertEqual(response.json()['counts']['publie'], 4)

    def test_enseignant_peut_creer_une_evaluation_et_saisir_une_note(self):
        entete = self.entete_auth('ensb')
        options = self.client.get('/api/mobile/teacher/options/', **entete).json()
        self.assertTrue(options['subjects'])
        self.assertTrue(options['evaluation_types'])

        creation = self.client.post(
            '/api/mobile/teacher/evaluations/',
            data=json.dumps({
                'subject_id': options['subjects'][0]['id'],
                'type_id': options['evaluation_types'][0]['id'],
                'date': date.today().isoformat(),
                'bareme': '20',
                'coefficient': '1',
            }),
            content_type='application/json',
            **entete,
        )
        self.assertEqual(creation.status_code, 201)
        evaluation_id = creation.json()['evaluation']['id']

        detail = self.client.get(
            f'/api/mobile/teacher/evaluations/{evaluation_id}/', **entete)
        self.assertEqual(detail.status_code, 200)
        students = detail.json()['students']
        self.assertTrue(students)

        saisie = self.client.post(
            f'/api/mobile/teacher/evaluations/{evaluation_id}/',
            data=json.dumps({
                'submit': False,
                'notes': [{
                    'student_id': students[0]['id'],
                    'value': '12',
                    'absent': False,
                }],
            }),
            content_type='application/json',
            **entete,
        )
        self.assertEqual(saisie.status_code, 200)
        self.assertEqual(
            str(Note.objects.get(
                evaluation_id=evaluation_id,
                etudiant_id=students[0]['id'],
            ).valeur),
            '12.00',
        )

    def test_api_respecte_l_affectation_enseignant_et_le_cycle_admin(self):
        enseignant = self.entete_auth('ensa')
        evaluation_collegue = Evaluation.objects.get(
            matiere__intitule='Statistiques')
        interdit = self.client.get(
            f'/api/mobile/teacher/evaluations/{evaluation_collegue.pk}/',
            **enseignant,
        )
        self.assertEqual(interdit.status_code, 404)

        admin = self.entete_auth('admin')
        evaluation = Evaluation.objects.get(
            matiere__intitule='Java', type_evaluation__libelle='Examen')
        detail = self.client.get(
            f'/api/mobile/admin/evaluations/{evaluation.pk}/', **admin)
        self.assertEqual(detail.json()['evaluation']['a_statuer'], 1)

        decision = self.client.post(
            f'/api/mobile/admin/evaluations/{evaluation.pk}/',
            data=json.dumps({
                'action': 'absence',
                'note_id': Note.objects.get(
                    evaluation=evaluation,
                    etudiant__matricule='21INF004',
                ).pk,
                'decision': Note.INJUSTIFIEE,
            }),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(decision.status_code, 200)

        validation = self.client.post(
            f'/api/mobile/admin/evaluations/{evaluation.pk}/',
            data=json.dumps({'action': 'valider'}),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(validation.status_code, 200)
        evaluation.refresh_from_db()
        self.assertEqual(evaluation.statut, Evaluation.VALIDE)

        publication = self.client.post(
            f'/api/mobile/admin/evaluations/{evaluation.pk}/',
            data=json.dumps({'action': 'publier'}),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(publication.status_code, 200)
        evaluation.refresh_from_db()
        self.assertEqual(evaluation.statut, Evaluation.PUBLIE)

    def test_la_gestion_des_donnees_est_reservee_a_l_administration(self):
        admin = self.entete_auth('admin')
        reponse = self.client.get('/api/mobile/admin/data/', **admin)

        self.assertEqual(reponse.status_code, 200)
        ressources = reponse.json()['resources']
        self.assertTrue(ressources['students'])
        self.assertTrue(ressources['teachers'])
        self.assertTrue(ressources['classes'])
        self.assertIn('enrolled_count', ressources['classes'][0])

        etudiant = self.entete_auth('21INF001')
        refuse = self.client.get('/api/mobile/admin/data/', **etudiant)
        self.assertEqual(refuse.status_code, 403)

        enseignant = self.entete_auth('ensa')
        refuse = self.client.post(
            '/api/mobile/admin/data/programs/',
            data=json.dumps({
                'action': 'create',
                'data': {'name': 'Informatique'},
            }),
            content_type='application/json',
            **enseignant,
        )
        self.assertEqual(refuse.status_code, 403)

    def test_administration_mobile_cree_classe_et_compte_etudiant(self):
        admin = self.entete_auth('admin')
        filiere = Filiere.objects.create(nom='Gestion mobile')
        creation_classe = self.client.post(
            '/api/mobile/admin/data/classes/',
            data=json.dumps({
                'action': 'create',
                'data': {
                    'name': 'GM1',
                    'program_id': filiere.pk,
                    'headcount': 25,
                },
            }),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(creation_classe.status_code, 200)
        classe = Classe.objects.get(pk=creation_classe.json()['id'])
        self.assertEqual(classe.effectif, 25)

        creation_etudiant = self.client.post(
            '/api/mobile/admin/data/students/',
            data=json.dumps({
                'action': 'create',
                'data': {
                    'first_name': 'Awa',
                    'last_name': 'Traore',
                    'email': 'awa.traore.mobile@example.com',
                    'password': 'AwaSecurePassword2026!',
                    'matricule': 'GM1-001',
                    'class_id': classe.pk,
                },
            }),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(creation_etudiant.status_code, 200)
        etudiant = Etudiant.objects.get(pk=creation_etudiant.json()['id'])
        self.assertEqual(etudiant.classe, classe)
        self.assertEqual(etudiant.utilisateur.role, Utilisateur.ETUDIANT)
        self.assertEqual(etudiant.utilisateur.get_username(), 'GM1-001')

    def test_administration_mobile_affecte_une_matiere_a_un_enseignant(self):
        admin = self.entete_auth('admin')
        matiere = next(iter(self.client.get(
            '/api/mobile/admin/data/', **admin).json()['resources']['subjects']))
        creation_enseignant = self.client.post(
            '/api/mobile/admin/data/teachers/',
            data=json.dumps({
                'action': 'create',
                'data': {
                    'username': 'mobile_teacher',
                    'first_name': 'Nadia',
                    'last_name': 'Kone',
                    'email': 'nadia.kone.mobile@example.com',
                    'password': 'TeacherSecurePassword2026!',
                },
            }),
            content_type='application/json',
            **admin,
        )
        self.assertEqual(creation_enseignant.status_code, 200)
        enseignant = Enseignant.objects.get(pk=creation_enseignant.json()['id'])

        affectation = self.client.post(
            '/api/mobile/admin/data/assignments/',
            data=json.dumps({
                'action': 'create',
                'data': {
                    'teacher_id': enseignant.pk,
                    'subject_id': matiere['id'],
                },
            }),
            content_type='application/json',
            **admin,
        )

        self.assertEqual(affectation.status_code, 200)
        self.assertTrue(Affectation.objects.filter(
            enseignant=enseignant, matiere_id=matiere['id']).exists())
