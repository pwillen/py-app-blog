"""
Tests for the TMDB API client.
"""

from unittest.mock import patch

import httpx
from django.test import SimpleTestCase, override_settings
from pydantic import ValidationError

from toplists.services.tmdb import TMDBClient, TMDBMovie


class TMDBMovieTests(SimpleTestCase):
    def test_release_date_is_converted_to_year(self):
        movie = TMDBMovie.model_validate(
            {
                "id": 123,
                "title": "Blade Runner",
                "release_date": "1982-06-25",
            }
        )

        self.assertEqual(movie.release_year, 1982)

    def test_missing_release_date_returns_none(self):
        movie = TMDBMovie.model_validate(
            {
                "id": 123,
                "title": "Blade Runner",
            }
        )

        self.assertIsNone(movie.release_year)

    def test_empty_release_date_returns_none(self):
        movie = TMDBMovie.model_validate(
            {
                "id": 123,
                "title": "Blade Runner",
                "release_date": "",
            }
        )

        self.assertIsNone(movie.release_year)

    def test_invalid_release_date_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            TMDBMovie.model_validate(
                {
                    "id": 123,
                    "title": "Blade Runner",
                    "release_date": "not-a-date",
                }
            )

    def test_extra_fields_are_ignored(self):
        movie = TMDBMovie.model_validate(
            {
                "id": 123,
                "title": "Blade Runner",
                "release_date": "1982-06-25",
                "unknown_field": "ignored",
            }
        )

        self.assertEqual(movie.title, "Blade Runner")


@override_settings(
    TMDB_API_READ_ACCESS_TOKEN="test-token",
    API_USER_AGENT="Purple Static Tests/1.0",
)
class TMDBClientTests(SimpleTestCase):
    def create_client(self, handler):
        transport = httpx.MockTransport(handler)
        real_client = httpx.Client

        with patch(
                "toplists.services.tmdb.httpx.Client",
                side_effect=lambda **kwargs: real_client(
                    **kwargs,
                    transport=transport,
                ),
        ):
            client = TMDBClient()

        self.addCleanup(client.close)

        return client

    def test_search_movies_returns_search_response(self):
        def handler(request):
            self.assertEqual(request.url.path, "/3/search/movie")
            self.assertEqual(
                request.url.params["query"],
                "Blade Runner",
            )
            self.assertEqual(
                request.url.params["include_adult"],
                "false",
            )

            self.assertEqual(
                request.headers["Authorization"],
                "Bearer test-token",
            )
            self.assertEqual(
                request.headers["User-Agent"],
                "Purple Static Tests/1.0",
            )

            return httpx.Response(
                200,
                json={
                    "page": 1,
                    "results": [
                        {
                            "id": 78,
                            "title": "Blade Runner",
                            "release_date": "1982-06-25",
                            "poster_path": "/poster.jpg",
                            "overview": "A science fiction film.",
                        }
                    ],
                    "total_pages": 1,
                    "total_results": 1,
                },
            )

        client = self.create_client(handler)

        response = client.search_movies("Blade Runner")

        self.assertEqual(response.page, 1)
        self.assertEqual(response.total_results, 1)
        self.assertEqual(len(response.results), 1)

        movie = response.results[0]

        self.assertEqual(movie.id, 78)
        self.assertEqual(movie.title, "Blade Runner")
        self.assertEqual(movie.release_year, 1982)
        self.assertEqual(movie.poster_path, "/poster.jpg")

    def test_get_movie_returns_movie(self):
        def handler(request):
            self.assertEqual(request.url.path, "/3/movie/78")

            return httpx.Response(
                200,
                json={
                    "id": 78,
                    "title": "Blade Runner",
                    "release_date": "1982-06-25",
                    "poster_path": "/poster.jpg",
                    "overview": "A science fiction film.",
                },
            )

        client = self.create_client(handler)

        movie = client.get_movie(78)

        self.assertEqual(movie.id, 78)
        self.assertEqual(movie.title, "Blade Runner")
        self.assertEqual(movie.release_year, 1982)

    def test_search_movies_raises_http_error(self):
        def handler(request):
            return httpx.Response(
                500,
                json={"status_message": "Internal Server Error"},
            )

        client = self.create_client(handler)

        with self.assertRaises(httpx.HTTPStatusError):
            client.search_movies("Blade Runner")

    def test_get_movie_raises_http_error(self):
        def handler(request):
            return httpx.Response(
                404,
                json={"status_message": "Not Found"},
            )

        client = self.create_client(handler)

        with self.assertRaises(httpx.HTTPStatusError):
            client.get_movie(999999)

    def test_missing_api_token_raises_value_error(self):
        with (
            override_settings(TMDB_API_READ_ACCESS_TOKEN=""),
            patch("toplists.services.tmdb.httpx.Client") as mock_client,
        ):
            with self.assertRaisesMessage(
                ValueError,
                "TMDB API token is not configured.",
            ):
                TMDBClient()

        mock_client.assert_not_called()

    def test_context_manager_closes_client(self):
        def handler(request):
            return httpx.Response(200, json={})

        client = self.create_client(handler)
        http_client = client.client

        with client as tmdb:
            self.assertIs(tmdb, client)

        self.assertTrue(http_client.is_closed)