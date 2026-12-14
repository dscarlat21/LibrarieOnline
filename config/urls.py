from django.contrib import admin
from django.urls import include, path

urlpatterns = [path('admin/', admin.site.urls), path('', include('store.urls'))]
admin.site.site_header = 'Între pagini · Administrare'
admin.site.site_title = 'Librărie'
