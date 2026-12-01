"""
Tests for Toplists Movie admin
"""
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from toplists.models import Movie
from toplists.services.tmdb import TMDBMovie, TMDBSearchResponse

def tmdb_data_factory(**overrides):
    """Return raw TMDB movie data for tests"""
    data = {
        "id": 123,
        "title": "Test Movie",
        "release_date": "2025-01-01",
        "poster_path": "/test.jpg",
    }
    data.update(overrides)
    return data

def make_tmdb_movie(**overrides):
    """Return a validated TMDBMovie."""
    return TMDBMovie.model_validate(tmdb_data_factory(**overrides))

class MovieAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.superuser = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(self.superuser)

        self.search_url = reverse("admin:toplists_movie_tmdb_search")
        self.import_url = reverse("admin:toplists_movie_tmdb_import")

    @patch("toplists.admin.TMDBClient")
    def test_tmdb_search_returns_results(self, mock_client):
        movie_data = make_tmdb_movie()

        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.search_movies.return_value = TMDBSearchResponse.model_validate(
            {
                "page": 1,
                "total_pages": 1,
                "total_results": 1,
                "results": [tmdb_data_factory()],
            }
        )

        response = self.client.get(
            self.search_url,
            {"movie_query": "Test Movie"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Movie")
        mock_tmdb.search_movies.assert_called_once_with("Test Movie")

    @patch("toplists.admin.TMDBClient")
    def test_tmdb_search_handles_api_error(self, mock_client):
        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.search_movies.side_effect = httpx.HTTPError(
            "Connection failed"
        )

        response = self.client.get(
            self.search_url,
            {"movie_query": "Test Movie"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "TMDB search failed")

    @patch("toplists.admin.TMDBClient")
    def test_import_creates_movie(self, mock_client):
        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.get_movie.return_value = make_tmdb_movie()

        response = self.client.post(
            self.import_url,
            {"tmdb_id": 123},
        )

        movie = Movie.objects.get(tmdb_id=123)

        self.assertEqual(movie.title, "Test Movie")
        self.assertEqual(movie.release_year, 2025)
        self.assertEqual(movie.poster_path, "/test.jpg")

        self.assertRedirects(
            response,
            reverse("admin:toplists_movie_change", args=[movie.pk]),
        )
        mock_tmdb.get_movie.assert_called_once_with(123)

    @patch("toplists.admin.TMDBClient")
    def test_import_updates_existing_movie(self, mock_client):
        movie = Movie.objects.create(
            title="Old Title",
            release_year=2020,
            tmdb_id=123,
        )

        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.get_movie.return_value = make_tmdb_movie(
            title="Updated Title",
        )

        response = self.client.post(
            self.import_url,
            {"tmdb_id": 123},
        )

        movie.refresh_from_db()

        self.assertEqual(movie.title, "Updated Title")
        self.assertEqual(movie.release_year, 2025)
        self.assertEqual(Movie.objects.count(), 1)

        self.assertRedirects(
            response,
            reverse("admin:toplists_movie_change", args=[movie.pk]),
        )

    @patch("toplists.admin.TMDBClient")
    def test_import_redirects_to_manual_creation_without_release_year(
            self,
            mock_client,
    ):
        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.get_movie.return_value = make_tmdb_movie(
            release_date="",
        )

        response = self.client.post(
            self.import_url,
            {"tmdb_id": 123},
        )

        query_params = urlencode({
            "title": "Test Movie",
            "tmdb_id": 123,
            "poster_path": "/test.jpg",
        })

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"{reverse('admin:toplists_movie_add')}?{query_params}",
        )
        self.assertEqual(Movie.objects.count(), 0)

    def test_import_rejects_invalid_tmdb_id(self):
        response = self.client.post(
            self.import_url,
            {"tmdb_id": "not-an-id"},
        )

        self.assertRedirects(response, self.search_url)
        self.assertEqual(Movie.objects.count(), 0)

    @patch("toplists.admin.TMDBClient")
    def test_import_handles_api_error(self, mock_client):
        mock_tmdb = mock_client.return_value.__enter__.return_value
        mock_tmdb.get_movie.side_effect = httpx.HTTPError(
            "Connection failed"
        )

        response = self.client.post(
            self.import_url,
            {"tmdb_id": 123},
        )

        self.assertRedirects(response, self.search_url)
        self.assertEqual(Movie.objects.count(), 0)