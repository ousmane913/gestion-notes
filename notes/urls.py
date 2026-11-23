from django.urls import path

from . import views

urlpatterns = [
    path('', views.espace_enseignant, name='espace_enseignant'),
    path('evaluations/nouvelle/', views.evaluation_nouvelle, name='evaluation_nouvelle'),
    path('evaluations/<int:pk>/', views.evaluation_saisie, name='evaluation_saisie'),
]
