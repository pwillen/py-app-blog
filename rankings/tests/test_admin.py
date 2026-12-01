"""
Tests for Rankings admin
"""

from types import SimpleNamespace
from unittest.mock import Mock

from django.contrib import admin
from django.test import RequestFactory, TestCase

from rankings.admin import MovieEvaluationAdmin
from rankings.models import (
    EvaluationCategory,
    MovieCategoryRating,
    MovieEvaluation,
)
from toplists.models import Movie


class MovieEvaluationAdminTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.movie = Movie.objects.create(
            title="Test Movie",
            release_year=2025,
        )
        self.evaluation = MovieEvaluation.objects.create(
            movie=self.movie,
        )
        self.model_admin = MovieEvaluationAdmin(
            MovieEvaluation,
            admin.site,
        )

    def save_related(self):
        request = self.factory.post("/admin/")
        form = SimpleNamespace(
            instance=self.evaluation,
            save_m2m=Mock(),
        )

        self.model_admin.save_related(
            request,
            form,
            [],
            change=True,
        )

    def test_creates_missing_category_ratings(self):
        categories = EvaluationCategory.objects.all()

        self.save_related()

        ratings = MovieCategoryRating.objects.filter(
            evaluation=self.evaluation,
        )

        self.assertEqual(ratings.count(), categories.count())
        self.assertSetEqual(
            set(ratings.values_list("category_id", flat=True)),
            set(categories.values_list("id", flat=True)),
        )

    def test_preserves_existing_ratings(self):
        category = EvaluationCategory.objects.first()

        MovieCategoryRating.objects.create(
            evaluation=self.evaluation,
            category=category,
            score=8,
        )

        self.save_related()

        rating = MovieCategoryRating.objects.get(
            evaluation=self.evaluation,
            category=category,
        )

        self.assertEqual(rating.score, 8)
        self.assertEqual(
            MovieCategoryRating.objects.filter(
                evaluation=self.evaluation,
            ).count(),
            EvaluationCategory.objects.count(),
        )
