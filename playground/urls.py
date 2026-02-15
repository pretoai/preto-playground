"""URL configuration for preto-playground project."""

from django.contrib import admin
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
]

# Customize admin site
admin.site.site_header = "Preto Playground Admin"
admin.site.site_title = "Preto Playground"
admin.site.index_title = "Traffic Simulation Management"
