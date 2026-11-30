from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

login_view = auth_views.LoginView.as_view(
    template_name="registration/login.html",
    redirect_authenticated_user=False,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    path("", login_view, name="home"),
    path("login/", login_view, name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # Rutas principales de SIDINO
    path("", include("apps.core.urls")),

    # Gestión de usuarios institucionales
    path("usuarios/", include("apps.users.urls")),
]

# Archivos multimedia durante el desarrollo
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
