from decimal import Decimal as D
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from comptes.models import Utilisateur
from notes import calculs, services
from notes.models import Evaluation, Journal, Note
from scolarite.models import Etudiant, Matiere


class BaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('charger_donnees_test', stdout=StringIO())
        cls.admin = Utilisateur.objects.get(username='admin')
        cls.ensa = Utilisateur.objects.get(username='ensa')
        cls.ensb = Utilisateur.objects.get(username='ensb')

    def etu(self, matricule):
        return Etudiant.objects.get(matricule=matricule)

    def evaluation(self, matiere, nom_type):
        return Evaluation.objects.get(matiere__intitule=matiere, type_evaluation__libelle=nom_type)


class CalculsTest(BaseTest):
    def test_moyennes_generales_calculees_a_la_main(self):
        attendu = {'21INF001': '14.13', '21INF002': '12.19', '21INF003': '16.38',
                   '21INF004': '9.75', '21INF005': '13.50'}
        for matricule, valeur in attendu.items():
            self.assertEqual(calculs.moyenne_generale(self.etu(matricule)), D(valeur), matricule)

    def test_moyennes_de_matiere_avec_bareme_et_absences(self):
        ia = Matiere.objects.get(intitule='Intelligence artificielle')
        attendu = {'21INF001': '14.00', '21INF002': '12.67', '21INF003': '16.67',
                   '21INF004': '8.00',   # devoir injustifié = 0
                   '21INF005': '16.00'}  # examen justifié = exclu
        for matricule, valeur in attendu.items():
            self.assertEqual(calculs.moyenne_matiere(self.etu(matricule), ia), D(valeur), matricule)

    def test_matiere_sans_evaluation_publiee(self):
        stat = Matiere.objects.get(intitule='Statistiques')
        self.assertIsNone(calculs.moyenne_matiere(self.etu('21INF001'), stat))

    def test_releve(self):
        releve = calculs.releve(self.etu('21INF001'))
        self.assertEqual(len(releve['lignes']), 4)
        self.assertEqual(releve['moyenne_generale'], D('14.13'))


class WorkflowTest(BaseTest):
    def test_saisie_reservee_a_l_enseignant_affecte(self):
        stat = self.evaluation('Statistiques', 'Devoir')
        with self.assertRaises(services.ErreurMetier):
            services.saisir_note(stat, self.etu('21INF001'), self.ensa, valeur='12')  # ensa n'enseigne pas la statistique

    def test_note_hors_bareme_refusee(self):
        stat = self.evaluation('Statistiques', 'Devoir')
        with self.assertRaises(services.ErreurMetier):
            services.saisir_note(stat, self.etu('21INF001'), self.ensb, valeur='21')

    def test_soumission_exige_toutes_les_notes(self):
        stat = self.evaluation('Statistiques', 'Devoir')
        for matricule in ['21INF001', '21INF002', '21INF003', '21INF004']:
            services.saisir_note(stat, self.etu(matricule), self.ensb, valeur='12')
        with self.assertRaises(services.ErreurMetier):
            services.soumettre(stat, self.ensb)
        services.saisir_note(stat, self.etu('21INF005'), self.ensb, absent=True)
        services.soumettre(stat, self.ensb)
        stat.refresh_from_db()
        self.assertEqual(stat.statut, Evaluation.SOUMIS)
        with self.assertRaises(services.ErreurMetier):  # saisie verrouillée après soumission
            services.saisir_note(stat, self.etu('21INF001'), self.ensb, valeur='15')

    def test_validation_bloquee_tant_qu_une_absence_est_a_statuer(self):
        java = self.evaluation('Java', 'Examen')
        with self.assertRaises(services.ErreurMetier):
            services.valider(java, self.admin)
        note = Note.objects.get(evaluation=java, etudiant=self.etu('21INF004'))
        services.trancher_absence(note, Note.INJUSTIFIEE, self.admin)
        services.valider(java, self.admin)
        services.publier(java, self.admin)
        # Java : devoir 10 (coef 1) et examen injustifié = 0 (coef 2) => 10/3
        self.assertEqual(calculs.moyenne_matiere(self.etu('21INF004'), java.matiere), D('3.33'))

    def test_renvoi_sans_motif_refuse_et_droits_admin(self):
        java = self.evaluation('Java', 'Examen')
        with self.assertRaises(services.ErreurMetier):
            services.renvoyer(java, self.admin, '  ')
        with self.assertRaises(services.ErreurMetier):
            services.valider(java, self.ensa)
        services.renvoyer(java, self.admin, 'Vérifier la note de Yao Kévin')
        java.refresh_from_db()
        self.assertEqual((java.statut, java.motif_renvoi), (Evaluation.BROUILLON, 'Vérifier la note de Yao Kévin'))

    def test_depublication_et_correction_sont_journalisees(self):
        devoir = self.evaluation('Java', 'Devoir')
        note = Note.objects.get(evaluation=devoir, etudiant=self.etu('21INF001'))
        services.corriger_note(note, '16', self.admin)
        entree = Journal.objects.get(action='correction_note')
        self.assertEqual((entree.ancienne_valeur, entree.nouvelle_valeur), ('15.00', '16.00'))
        services.depublier(devoir, self.admin)
        self.assertTrue(Journal.objects.filter(action='depublication').exists())
        with self.assertRaises(services.ErreurMetier):  # plus publiée : la correction n'est plus permise
            services.corriger_note(note, '17', self.admin)


class AccesTest(BaseTest):
    def test_chaque_role_arrive_dans_son_espace(self):
        for username, url in [('21INF001', '/etudiant/'), ('ensa', '/enseignant/'), ('admin', '/administration/')]:
            self.client.login(username=username, password='motdepasse123')
            reponse = self.client.get('/')
            self.assertRedirects(reponse, url, fetch_redirect_response=False)
            self.client.logout()

    def test_un_etudiant_ne_peut_pas_entrer_chez_l_administration(self):
        self.client.login(username='21INF001', password='motdepasse123')
        self.assertEqual(self.client.get('/administration/').status_code, 403)


class EspaceEnseignantTest(BaseTest):
    def connecter(self, username):
        self.assertTrue(self.client.login(username=username, password='motdepasse123'))

    def statistiques(self):
        return self.evaluation('Statistiques', 'Devoir')

    def donnees(self, valeurs, presence=None):
        donnees = {}
        for etudiant, valeur in zip(Etudiant.objects.order_by('matricule'), valeurs):
            donnees[f'note_{etudiant.pk}'] = valeur
            donnees[f'presence_{etudiant.pk}'] = (presence or {}).get(etudiant.matricule, 'present')
        return donnees

    def test_la_liste_ne_montre_que_les_evaluations_de_l_enseignant(self):
        self.connecter('ensa')
        reponse = self.client.get('/enseignant/')
        self.assertContains(reponse, 'Java')
        self.assertContains(reponse, 'Intelligence artificielle')
        self.assertNotContains(reponse, 'Statistiques')

    def test_l_espace_affiche_le_nom_de_l_enseignant(self):
        self.connecter('ensa')
        self.assertContains(
            self.client.get('/enseignant/'),
            'Bienvenue, Enseignant A, sur votre espace enseignant',
        )

    def test_un_enseignant_ne_peut_pas_ouvrir_l_evaluation_d_un_collegue(self):
        self.connecter('ensa')
        self.assertEqual(self.client.get(f'/enseignant/evaluations/{self.statistiques().pk}/').status_code, 404)

    def test_creation_d_une_evaluation(self):
        self.connecter('ensb')
        matiere = Matiere.objects.get(intitule='Statistiques')
        type_ = self.statistiques().type_evaluation
        url = '/enseignant/evaluations/nouvelle/'
        donnees = {'matiere': matiere.pk, 'type_evaluation': type_.pk, 'date_evaluation': '2026-11-20',
                   'bareme': '10', 'coefficient': '2'}
        self.client.post(url, {**donnees, 'bareme': '15'})  # barème interdit
        self.assertEqual(Evaluation.objects.filter(matiere=matiere).count(), 1)
        reponse = self.client.post(url, donnees)
        nouvelle = Evaluation.objects.filter(matiere=matiere, bareme=10).get()
        self.assertRedirects(reponse, f'/enseignant/evaluations/{nouvelle.pk}/')
        self.assertEqual(nouvelle.statut, Evaluation.BROUILLON)

    def test_enregistrement_en_brouillon_puis_soumission(self):
        self.connecter('ensb')
        url = f'/enseignant/evaluations/{self.statistiques().pk}/'
        self.client.post(url, {**self.donnees(['12', '13,5', '9', '', '14']), 'enregistrer': ''})
        self.assertEqual(Note.objects.get(evaluation=self.statistiques(), etudiant=self.etu('21INF002')).valeur, D('13.50'))
        reponse = self.client.post(url, {**self.donnees(['12', '13,5', '9', '', '14']), 'soumettre': ''})  # note manquante
        self.assertContains(reponse, 'Notes manquantes')
        self.assertEqual(self.statistiques().statut, Evaluation.BROUILLON)
        reponse = self.client.post(url, {**self.donnees(['12', '13,5', '9', '', '14'], {'21INF004': 'absent'}),
                                         'soumettre': ''})
        self.assertRedirects(reponse, '/enseignant/')
        self.statistiques().refresh_from_db()
        evaluation = Evaluation.objects.get(pk=self.statistiques().pk)
        self.assertEqual(evaluation.statut, Evaluation.SOUMIS)
        self.assertEqual(Note.objects.get(evaluation=evaluation, etudiant=self.etu('21INF004')).absence, Note.A_STATUER)
        self.assertEqual(self.client.get(url).status_code, 200)  # lecture seule après soumission

    def test_une_erreur_n_enregistre_aucune_note(self):
        self.connecter('ensb')
        url = f'/enseignant/evaluations/{self.statistiques().pk}/'
        reponse = self.client.post(url, {**self.donnees(['12', '25', '9', '10', '14']), 'enregistrer': ''})
        self.assertContains(reponse, 'Traoré')  # le message nomme l'étudiant fautif
        self.assertEqual(Note.objects.filter(evaluation=self.statistiques()).count(), 0)

    def test_le_motif_de_renvoi_est_affiche(self):
        java = self.evaluation('Java', 'Examen')
        services.renvoyer(java, self.admin, 'Revoir la note de Yao')
        self.connecter('ensa')
        self.assertContains(self.client.get(f'/enseignant/evaluations/{java.pk}/'), 'Revoir la note de Yao')

    def test_creer_evaluation_refuse_pour_une_matiere_non_affectee(self):
        stat = Matiere.objects.get(intitule='Statistiques')
        with self.assertRaises(services.ErreurMetier):
            services.creer_evaluation(self.ensa, stat, self.statistiques().type_evaluation, '2026-11-20', 20, 1)


class EspaceAdminTest(BaseTest):
    def connecter(self, username='admin'):
        self.assertTrue(self.client.login(username=username, password='motdepasse123'))

    def java(self):
        return self.evaluation('Java', 'Examen')

    def url(self, evaluation):
        return f'/administration/evaluations/{evaluation.pk}/'

    def statut(self, evaluation):
        return Evaluation.objects.get(pk=evaluation.pk).statut

    def test_acces_reserve_a_l_administrateur(self):
        self.connecter('ensa')
        self.assertEqual(self.client.get('/administration/').status_code, 403)
        self.assertEqual(self.client.post(self.url(self.java()), {'action': 'valider'}).status_code, 403)
        self.assertEqual(self.statut(self.java()), Evaluation.SOUMIS)

    def test_tableau_de_validation(self):
        self.connecter()
        reponse = self.client.get('/administration/')
        self.assertContains(reponse, 'Java')
        self.assertContains(reponse, '1 absence à statuer')
        self.assertEqual(reponse.context['compte']['publie'], 4)

    def test_cycle_complet_par_les_ecrans(self):
        self.connecter()
        java, url = self.java(), self.url(self.java())
        reponse = self.client.post(url, {'action': 'valider'}, follow=True)  # absence à statuer : refus
        self.assertContains(reponse, 'restent à statuer')
        self.assertEqual(self.statut(java), Evaluation.SOUMIS)
        note = Note.objects.get(evaluation=java, etudiant=self.etu('21INF004'))
        self.client.post(url, {'action': 'absence', 'note': note.pk, 'decision': 'injustifiee'})
        self.client.post(url, {'action': 'valider'})
        self.assertEqual(self.statut(java), Evaluation.VALIDE)
        self.client.post(url, {'action': 'publier'})
        self.assertEqual(self.statut(java), Evaluation.PUBLIE)
        self.assertEqual(calculs.moyenne_matiere(self.etu('21INF004'), java.matiere), D('3.33'))
        self.client.post(url, {'action': 'depublier'})
        self.assertEqual(self.statut(java), Evaluation.VALIDE)

    def test_renvoi_exige_un_motif(self):
        self.connecter()
        java, url = self.java(), self.url(self.java())
        reponse = self.client.post(url, {'action': 'renvoyer', 'motif': ' '}, follow=True)
        self.assertContains(reponse, 'motif du renvoi est obligatoire')
        self.client.post(url, {'action': 'renvoyer', 'motif': 'Revoir une note'})
        self.assertEqual(self.statut(java), Evaluation.BROUILLON)

    def test_correction_d_une_note_publiee_et_journal(self):
        self.connecter()
        devoir = self.evaluation('Java', 'Devoir')
        note = Note.objects.get(evaluation=devoir, etudiant=self.etu('21INF001'))
        self.client.post(self.url(devoir), {'action': 'corriger', 'note': note.pk, 'valeur': '16,5'})
        note.refresh_from_db()
        self.assertEqual(note.valeur, D('16.50'))
        reponse = self.client.get('/administration/journal/')
        self.assertContains(reponse, 'Correction de note')
        self.assertContains(reponse, 'Aya Kouassi')
        self.assertContains(reponse, '15.00 → 16.50')

    def test_referentiels(self):
        self.connecter()
        reponse = self.client.get('/administration/referentiels/')
        self.assertContains(reponse, 'Enseignant A')
        for onglet in ['filieres', 'classes', 'matieres', 'types', 'periodes', 'inconnu']:
            self.assertEqual(self.client.get('/administration/referentiels/', {'onglet': onglet}).status_code, 200)


class EspaceEtudiantTest(BaseTest):
    def releve(self, matricule, **params):
        self.assertTrue(self.client.login(username=matricule, password='motdepasse123'))
        return self.client.get('/etudiant/', params)

    def test_releve_d_aya(self):
        reponse = self.releve('21INF001')
        self.assertContains(reponse, '14,13')  # moyenne générale
        self.assertContains(reponse, 'En attente de publication')  # Statistiques : rien de publié
        self.assertContains(reponse, 'Calculée sur 3 matières sur 4')
        self.assertEqual(len(reponse.context['details']), 4)  # seules les notes publiées
        self.assertNotContains(reponse, '9,75')  # moyenne d'un autre étudiant

    def test_les_notes_non_publiees_restent_invisibles_puis_apparaissent(self):
        reponse = self.releve('21INF001')
        java = next(l for l in reponse.context['releve']['lignes'] if l['matiere'].intitule == 'Java')
        self.assertEqual(java['moyenne'], D('15.00'))  # seul le devoir est publié
        examen = self.evaluation('Java', 'Examen')
        note = Note.objects.get(evaluation=examen, etudiant=self.etu('21INF004'))
        services.trancher_absence(note, Note.INJUSTIFIEE, self.admin)
        services.valider(examen, self.admin)
        services.publier(examen, self.admin)
        reponse = self.releve('21INF001')
        java = next(l for l in reponse.context['releve']['lignes'] if l['matiere'].intitule == 'Java')
        self.assertEqual(java['moyenne'], D('15.67'))  # (15 x 1 + 16 x 2) / 3

    def test_absences_expliquees(self):
        self.assertContains(self.releve('21INF004'), 'Absent (injustifié, compte pour 0)')
        self.assertContains(self.releve('21INF005'), 'Absent (justifié, exclu du calcul)')

    def test_acces(self):
        self.assertEqual(self.releve('21INF001', periode='999').status_code, 200)  # période inconnue : défaut
        self.client.logout()
        self.assertEqual(self.client.get('/etudiant/').status_code, 302)  # non connecté
        self.client.login(username='ensa', password='motdepasse123')
        self.assertEqual(self.client.get('/etudiant/').status_code, 403)


class RangTest(BaseTest):
    def page(self, matricule):
        self.assertTrue(self.client.login(username=matricule, password='motdepasse123'))
        return self.client.get('/etudiant/')

    def test_rangs_du_jeu_de_donnees(self):
        # moyennes : Koné 16,38 ; Kouassi 14,13 ; Bamba 13,50 ; Traoré 12,19 ; Yao 9,75
        attendu = {'21INF003': 1, '21INF001': 2, '21INF005': 3, '21INF002': 4, '21INF004': 5}
        for matricule, rang in attendu.items():
            resultat = calculs.rang(self.etu(matricule))
            self.assertEqual((resultat['rang'], resultat['ex_aequo'], resultat['classes']), (rang, False, 5), matricule)

    def test_le_calcul_de_la_classe_donne_les_memes_moyennes_que_le_calcul_individuel(self):
        etudiants = list(Etudiant.objects.all())
        moyennes = calculs.moyennes_classe(etudiants[0].classe)
        for etudiant in etudiants:
            self.assertEqual(moyennes[etudiant.pk], calculs.moyenne_generale(etudiant), etudiant.matricule)

    def test_ex_aequo_partagent_le_meme_rang(self):
        # Traoré reçoit exactement les notes de Kouassi : tous deux 14,13
        for intitule, nom_type, valeur in [('Java', 'Devoir', '15'), ('Probabilités', 'Devoir', '13'),
                                           ('Intelligence artificielle', 'Examen', '14')]:
            Note.objects.filter(etudiant=self.etu('21INF002'), evaluation=self.evaluation(intitule, nom_type)).update(valeur=valeur)
        ia_devoir = Evaluation.objects.get(matiere__intitule='Intelligence artificielle', type_evaluation__libelle='Devoir')
        Note.objects.filter(etudiant=self.etu('21INF002'), evaluation=ia_devoir).update(valeur='7')
        rangs = {m: calculs.rang(self.etu(m)) for m in ['21INF001', '21INF002', '21INF003', '21INF004', '21INF005']}
        self.assertEqual([rangs[m]['rang'] for m in ['21INF003', '21INF001', '21INF002', '21INF005', '21INF004']],
                         [1, 2, 2, 4, 5])
        self.assertTrue(rangs['21INF001']['ex_aequo'] and rangs['21INF002']['ex_aequo'])
        self.assertFalse(rangs['21INF003']['ex_aequo'])

    def test_affichage_du_rang_avec_l_effectif(self):
        reponse = self.page('21INF001')
        self.assertContains(reponse, 'Rang dans la classe')
        self.assertEqual(reponse.context['rang_texte'], '2e')
        self.assertContains(reponse, 'sur 5')
        self.assertContains(reponse, 'rang provisoire')  # Statistiques n'est pas encore publiée
        self.assertEqual(self.page('21INF003').context['rang_texte'], '1er')

    def test_pas_de_rang_tant_que_l_effectif_n_est_pas_renseigne(self):
        classe = self.etu('21INF001').classe
        classe.effectif = None
        classe.save()
        reponse = self.page('21INF001')
        self.assertNotContains(reponse, 'Rang dans la classe')
        self.assertContains(reponse, 'dès que l’effectif de la classe aura été renseigné')
        classe.effectif = 32  # l'effectif saisi peut dépasser le nombre d'inscrits
        classe.save()
        self.assertContains(self.page('21INF001'), 'sur 32')

    def test_l_effectif_ne_peut_pas_etre_inferieur_aux_inscrits(self):
        from django.core.exceptions import ValidationError
        classe = self.etu('21INF001').classe
        classe.effectif = 3
        with self.assertRaises(ValidationError):
            classe.full_clean()
        classe.effectif = 5
        classe.full_clean()
        classe.effectif = None
        classe.full_clean()

    def test_effectif_visible_dans_les_referentiels(self):
        self.client.login(username='admin', password='motdepasse123')
        reponse = self.client.get('/administration/referentiels/', {'onglet': 'classes'})
        self.assertContains(reponse, 'Effectif')
        self.assertContains(reponse, '<td>5</td>', html=False)


class EtatMatiereTest(BaseTest):
    def lignes(self, matricule='21INF001'):
        self.client.login(username=matricule, password='motdepasse123')
        reponse = self.client.get('/etudiant/')
        return reponse, {l['matiere'].intitule: l for l in reponse.context['releve']['lignes']}

    def test_etats_des_matieres(self):
        reponse, lignes = self.lignes()
        self.assertEqual({k: v['etat'] for k, v in lignes.items()},
                         {'Java': 'provisoire', 'Probabilités': 'provisoire',
                          'Intelligence artificielle': 'complete', 'Statistiques': 'attente'})
        self.assertEqual((lignes['Java']['nb_publiees'], lignes['Java']['nb_evaluations']), (1, 2))
        for texte in ['Moyenne provisoire', 'Moyenne complète', 'En attente de publication', '1 évaluation sur 2 publiée']:
            self.assertContains(reponse, texte)
        self.assertNotContains(reponse, 'Publiée</span>')  # l'ancien libellé trompeur a disparu

    def test_une_matiere_devient_complete_apres_publication(self):
        examen = self.evaluation('Java', 'Examen')
        note = Note.objects.get(evaluation=examen, etudiant=self.etu('21INF004'))
        services.trancher_absence(note, Note.JUSTIFIEE, self.admin)
        services.valider(examen, self.admin)
        services.publier(examen, self.admin)
        _, lignes = self.lignes()
        self.assertEqual(lignes['Java']['etat'], 'complete')

    def test_matiere_sans_evaluation_est_en_attente(self):
        from scolarite.models import Matiere as M
        M.objects.create(intitule='Réseaux', coefficient=2, classe=self.etu('21INF001').classe,
                         periode=M.objects.first().periode)
        _, lignes = self.lignes()
        self.assertEqual((lignes['Réseaux']['etat'], lignes['Réseaux']['nb_evaluations']), ('attente', 0))

    def test_un_etudiant_ne_voit_pas_les_notes_non_publiees(self):
        reponse, _ = self.lignes()
        valeurs_non_publiees = [Note.objects.get(evaluation=self.evaluation('Java', 'Examen'), etudiant=self.etu('21INF001')).valeur,
                                Note.objects.get(evaluation=self.evaluation('Probabilités', 'Examen'), etudiant=self.etu('21INF001')).valeur]
        self.assertEqual(valeurs_non_publiees, [D('16.00'), D('14.00')])
        self.assertEqual(len(reponse.context['details']), 4)  # uniquement les 4 évaluations publiées
        self.assertNotContains(reponse, '16 / 20')  # note de l'examen de Java, soumis
