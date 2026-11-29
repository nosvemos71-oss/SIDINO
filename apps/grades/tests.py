from decimal import Decimal
from unittest.mock import Mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.urls import reverse
from django.test import SimpleTestCase, TestCase

from apps.academics.models import AcademicGroup, AcademicPeriod, Course, GroupEnrollment

from .services import (
    STATUS_INSUFFICIENT_DATA,
    STATUS_OK,
    average_for_enrollment_period,
    calculate_average,
)


class AverageRuleTests(SimpleTestCase):
    def test_average_uses_equal_weights_and_rounds_half_up(self):
        result = calculate_average([Decimal("4.00"), Decimal("3.00"), Decimal("2.00")])

        self.assertEqual(result.average, Decimal("3.00"))
        self.assertEqual(result.count, 3)
        self.assertEqual(result.status, STATUS_OK)

    def test_average_rounds_half_up_to_two_decimals(self):
        result = calculate_average([Decimal("1.00"), Decimal("1.01"), Decimal("1.02")])

        self.assertEqual(result.average, Decimal("1.01"))

    def test_no_valid_grades_returns_defined_status(self):
        result = calculate_average([])

        self.assertIsNone(result.average)
        self.assertEqual(result.count, 0)
        self.assertEqual(result.status, STATUS_INSUFFICIENT_DATA)

    def test_minimum_count_is_enforced(self):
        result = calculate_average([Decimal("4.50")], minimum_count=2)

        self.assertIsNone(result.average)
        self.assertEqual(result.status, STATUS_INSUFFICIENT_DATA)

    def test_selected_period_queries_only_valid_grades(self):
        enrollment = Mock(period_id=7)
        period = Mock(pk=7)
        enrollment.grades.filter.return_value.values_list.return_value = [
            Decimal("4.00"), Decimal("3.00")
        ]

        result = average_for_enrollment_period(enrollment, period)

        enrollment.grades.filter.assert_called_once_with(is_valid=True)
        self.assertEqual(result.average, Decimal("3.50"))

    def test_different_selected_period_returns_insufficient_data(self):
        enrollment = Mock(period_id=7)
        period = Mock(pk=8)

        result = average_for_enrollment_period(enrollment, period)

        enrollment.grades.filter.assert_not_called()
        self.assertEqual(result.status, STATUS_INSUFFICIENT_DATA)


class AverageViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("create_roles", verbosity=0)
        user_model = get_user_model()
        teacher = user_model.objects.create_user(username="teacher", password="pass1234")
        teacher.groups.add(Group.objects.get(name="Docente"))
        student = user_model.objects.create_user(
            username="student", first_name="Ana", last_name="Pérez", password="pass1234"
        )
        student.groups.add(Group.objects.get(name="Estudiante"))
        period = AcademicPeriod.objects.create(
            name="2026-1", start_date="2026-01-01", end_date="2026-06-30"
        )
        course = Course.objects.create(name="Matemáticas")
        group = AcademicGroup.objects.create(
            course=course, period=period, name="A", teacher=teacher
        )
        enrollment = GroupEnrollment.objects.create(student=student, group=group)
        cls.teacher = teacher
        cls.student = student
        cls.period = period
        cls.enrollment = enrollment

    def test_teacher_sees_average_using_only_valid_grades(self):
        from .models import Grade

        Grade.objects.create(enrollment=self.enrollment, name="Parcial", value="4.00")
        Grade.objects.create(
            enrollment=self.enrollment, name="Nota anulada", value="1.00", is_valid=False
        )
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("grades:averages"), {"period": self.period.pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "4,00")
        self.assertContains(response, "Calculado")

    def test_teacher_sees_defined_status_without_sufficient_grades(self):
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("grades:averages"), {"period": self.period.pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sin calificaciones suficientes")

    def test_student_cannot_access_teacher_average_view(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("grades:averages"))

        self.assertEqual(response.status_code, 403)

    def test_teacher_can_record_grade_for_assigned_group(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("grades:record"),
            {
                "enrollment": self.enrollment.pk,
                "name": "Parcial 1",
                "value": "4.25",
            },
        )

        self.assertRedirects(response, reverse("grades:record"))
        self.assertTrue(self.enrollment.grades.filter(value="4.25").exists())

    def test_teacher_cannot_record_grade_for_unassigned_group(self):
        other_teacher = get_user_model().objects.create_user(
            username="other-teacher", password="pass1234"
        )
        other_teacher.groups.add(Group.objects.get(name="Docente"))
        self.client.force_login(other_teacher)

        response = self.client.post(
            reverse("grades:record"),
            {
                "enrollment": self.enrollment.pk,
                "name": "No autorizado",
                "value": "4.25",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "disponibles")
        self.assertFalse(self.enrollment.grades.filter(name="No autorizado").exists())

    def test_grade_above_institutional_maximum_is_rejected(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("grades:record"),
            {
                "enrollment": self.enrollment.pk,
                "name": "Fuera de rango",
                "value": "5.01",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "entre 0 y 5")

