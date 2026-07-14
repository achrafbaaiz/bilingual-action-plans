from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.actionplans.comments import (
    add_plan_comment,
    resolve_plan_comment,
    visible_comments_for_plan,
)
from apps.actionplans.models import ActionPlan, PlanYear
from apps.departments.models import Department


class ActionPlanCommentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(
            code=Department.Code.GENERAL,
            name_fr="Direction generale",
            name_ar="المديرية العامة",
        )
        cls.other_department = Department.objects.create(
            code=Department.Code.PLANNING,
            name_fr="Direction planification",
            name_ar="مديرية التخطيط",
        )
        cls.plan_year = PlanYear.objects.create(current_year=2026)
        cls.plan = ActionPlan.objects.create(
            plan_year=cls.plan_year,
            department=cls.department,
            plan_type=ActionPlan.PlanType.ADVANCEMENT,
        )

    def make_user(self, **kwargs):
        return get_user_model().objects.create_user(
            username=kwargs.pop("username"),
            password="password",
            **kwargs,
        )

    def test_department_contributor_can_add_comment_without_touching_observations(self):
        actor = self.make_user(
            username="commenter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        comment = add_plan_comment(self.plan, actor=actor, body="Needs follow-up")

        self.assertEqual(comment.body, "Needs follow-up")
        self.assertEqual(comment.author, actor)
        self.assertFalse(comment.resolved)
        self.assertFalse(hasattr(comment, "observations"))

    def test_rejects_empty_comment(self):
        actor = self.make_user(
            username="empty-commenter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )

        with self.assertRaises(ValidationError):
            add_plan_comment(self.plan, actor=actor, body=" ")

    def test_rejects_cross_department_comment_access(self):
        actor = self.make_user(
            username="outside-commenter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.other_department,
        )

        with self.assertRaises(PermissionDenied):
            add_plan_comment(self.plan, actor=actor, body="Hidden")

    def test_manager_can_resolve_comment(self):
        author = self.make_user(
            username="comment-author",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        manager = self.make_user(
            username="comment-manager",
            role=get_user_model().Role.DIRECTION_MANAGER,
            department=self.department,
        )
        comment = add_plan_comment(self.plan, actor=author, body="Review this")

        resolve_plan_comment(comment, actor=manager)
        comment.refresh_from_db()

        self.assertTrue(comment.resolved)

    def test_visible_comments_are_department_scoped(self):
        actor = self.make_user(
            username="visible-commenter",
            role=get_user_model().Role.CONTRIBUTOR,
            department=self.department,
        )
        comment = add_plan_comment(self.plan, actor=actor, body="Visible")

        self.assertQuerySetEqual(
            visible_comments_for_plan(self.plan, actor=actor),
            [comment],
            transform=lambda item: item,
        )
