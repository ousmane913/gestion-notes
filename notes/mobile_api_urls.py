from django.urls import path

from . import mobile_api

app_name = 'mobile_api'

urlpatterns = [
    path('auth/login/', mobile_api.connexion_mobile, name='login'),
    path('auth/me/', mobile_api.profil_mobile, name='me'),
    path('student/report/', mobile_api.releve_mobile, name='student-report'),
    path('teacher/options/', mobile_api.options_enseignant_mobile, name='teacher-options'),
    path('teacher/evaluations/', mobile_api.evaluations_enseignant_mobile,
         name='teacher-evaluations'),
    path('teacher/evaluations/<int:pk>/', mobile_api.evaluation_enseignant_mobile,
         name='teacher-evaluation'),
    path('admin/evaluations/', mobile_api.evaluations_admin_mobile,
         name='admin-evaluations'),
    path('admin/evaluations/<int:pk>/', mobile_api.evaluation_admin_mobile,
         name='admin-evaluation'),
    path('admin/journal/', mobile_api.journal_admin_mobile, name='admin-journal'),
    path('admin/data/', mobile_api.donnees_admin_mobile, name='admin-data'),
    path('admin/data/<str:resource>/', mobile_api.modifier_donnees_admin_mobile,
         name='admin-data-resource'),
]
