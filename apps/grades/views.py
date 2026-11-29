from django.contrib.auth.decorators import permission_required
from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render

from apps.academics.models import AcademicPeriod, GroupEnrollment

from .services import STATUS_INSUFFICIENT_DATA, calculate_average


def _assigned_enrollments(user, period=None):
    queryset = GroupEnrollment.objects.filter(group__teacher=user)
    if period is not None:
        queryset = queryset.filter(period=period)
    return queryset.select_related("student", "group__course").prefetch_related("grades")


@permission_required("permissions.view_assigned_grades", raise_exception=True)
def averages(request):
    periods = AcademicPeriod.objects.order_by("-start_date", "-id")
    selected_period = periods.filter(pk=request.GET.get("period")).first()
    if selected_period is None:
        selected_period = periods.first()

    rows = []
    if selected_period is not None:
        enrollments = (
            _assigned_enrollments(request.user, selected_period)
            .order_by("student__last_name", "student__first_name")
        )
        for enrollment in enrollments:
            valid_values = [
                grade.value for grade in enrollment.grades.all() if grade.is_valid
            ]
            result = calculate_average(valid_values)
            rows.append(
                {
                    "enrollment": enrollment,
                    "result": result,
                    "has_average": result.average is not None,
                }
            )

    return render(
        request,
        "grades/averages.html",
        {
            "periods": periods,
            "selected_period": selected_period,
            "rows": rows,
            "insufficient_status": STATUS_INSUFFICIENT_DATA,
        },
    )


@permission_required("permissions.record_grades", raise_exception=True)
def record_grade(request):
    from .forms import GradeForm

    form = GradeForm(request.POST or None, teacher=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Calificación registrada correctamente.")
        return redirect("grades:record")
    return render(request, "grades/record.html", {"form": form})
