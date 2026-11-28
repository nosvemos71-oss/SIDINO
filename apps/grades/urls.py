from django.urls import path

from . import views

app_name = "grades"

urlpatterns = [
    path("averages/", views.averages, name="averages"),
    path("record/", views.record_grade, name="record"),
]
