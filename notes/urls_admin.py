from django.urls import path

from . import views_admin as v

urlpatterns = [
    path('', v.espace_admin, name='espace_admin'),
    path('evaluations/<int:pk>/', v.evaluation_admin, name='evaluation_admin'),
    path('referentiels/', v.admin_referentiels, name='admin_referentiels'),
    path('journal/', v.admin_journal, name='admin_journal'),
]
