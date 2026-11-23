from django.urls import path

from . import views_etudiant as v

urlpatterns = [path('', v.espace_etudiant, name='espace_etudiant')]
