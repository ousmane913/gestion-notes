from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/mobile/', include('notes.mobile_api_urls')),
    path('enseignant/', include('notes.urls')),
    path('administration/', include('notes.urls_admin')),
    path('etudiant/', include('notes.urls_etudiant')),
    path('', include('comptes.urls')),
]
