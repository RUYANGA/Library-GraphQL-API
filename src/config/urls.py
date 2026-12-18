"""
HTTP routes handled by Django.

`/graphql` is not listed here. It is routed in `config/asgi.py` so the same
URL serves both HTTP and WebSocket traffic.
"""

from django.contrib import admin
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
]
