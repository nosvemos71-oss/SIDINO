from django.urls import path

from . import views


app_name = "academics"

urlpatterns = [
    path("", views.assignment_list, name="assignment_list"),
    path("crear/", views.assignment_create, name="assignment_create"),
    path("<int:pk>/retirar/", views.assignment_retirar, name="assignment_retirar"),
    path("mis-asignaciones/", views.teacher_assignments, name="teacher_assignments"),
    path("", views.assignment_list, name="asignacion_list"),
    path("crear/", views.assignment_create, name="asignacion_create"),
    path("<int:pk>/retirar/", views.assignment_retirar, name="asignacion_retirar"),
    path("mis-asignaciones/", views.teacher_assignments, name="docente_asignaciones"),
]
