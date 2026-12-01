"""Tests for the MusicBrainz API client."""

from unittest.mock import patch

import httpx
from django.test import SimpleTestCase, override_settings

from toplists.services.musicbrainz import (
    MusicBrainzClient,
    MusicBrainzReleaseGroup,
    MusicBrainzSearchResponse,
)


class MusicBrainzReleaseGroupTests(SimpleTestCase):
    def setUp(self):
        self.release_group_data = {
            "id": "12345678-1234-1234-1234-123456789012",
            "title": "Loveless",
            "first-release-date": "1991-11-04",
            "artist-credit": [
                {
                    "name": "My Bloody Valentine",
                    "artist": {
                        "id": "abcdefgh-1234-1234-1234-123456789012",
                        "name": "My Bloody Valentine",
                    },
                    "joinphrase": "",
                }
            ],
        }

    def test_release_year_is_extracted(self):
        release_group = MusicBrainzReleaseGroup.model_validate(
            self.release_group_data
        )

        self.assertEqual(release_group.release_year, 1991)

    def test_missing_release_date_returns_none(self):
        data = {
            "id": "12345678-1234-1234-1234-123456789012",
            "title": "Loveless",
        }

        release_group = MusicBrainzReleaseGroup.model_validate(data)

        self.assertIsNone(release_group.release_year)

    def test_invalid_release_date_returns_none(self):
        data = {
            "id": "12345678-1234-1234-1234-123456789012",
            "title": "Loveless",
            "first-release-date": "unknown",
        }

        release_group = MusicBrainzReleaseGroup.model_validate(data)

        self.assertIsNone(release_group.release_year)

    def test_artist_name_returns_artist_credit(self):
        release_group = MusicBrainzReleaseGroup.model_validate(
            self.release_group_data
        )

        self.assertEqual(
            release_group.artist_name,
            "My Bloody Valentine",
        )

    def test_artist_name_preserves_join_phrases(self):
        data = {
            "id": "12345678-1234-1234-1234-123456789012",
            "title": "Collaboration",
            "artist-credit": [
                {
                    "name": "Artist One",
                    "artist": {
                        "id": "artist-one",
                        "name": "Artist One",
                    },
                    "joinphrase": " & ",
                },
                {
                    "name": "Artist Two",
                    "artist": {
                        "id": "artist-two",
                        "name": "Artist Two",
                    },
                    "joinphrase": "",
                },
            ],
        }

        release_group = MusicBrainzReleaseGroup.model_validate(data)

        self.assertEqual(
            release_group.artist_name,
            "Artist One & Artist Two",
        )

    def test_empty_artist_credit_returns_empty_string(self):
        release_group = MusicBrainzReleaseGroup.model_validate(
            {
                "id": "12345678-1234-1234-1234-123456789012",
                "title": "Loveless",
            }
        )

        self.assertEqual(release_group.artist_name, "")


class MusicBrainzSearchResponseTests(SimpleTestCase):
    def test_search_response_parses_release_groups(self):
        response = MusicBrainzSearchResponse.model_validate(
            {
                "count": 1,
                "offset": 0,
                "release-groups": [
                    {
                        "id": "12345678-1234-1234-1234-123456789012",
                        "title": "Loveless",
                        "first-release-date": "1991-11-04",
                    }
                ],
            }
        )

        self.assertEqual(response.count, 1)
        self.assertEqual(response.offset, 0)
        self.assertEqual(len(response.release_groups), 1)
        self.assertEqual(response.release_groups[0].title, "Loveless")


@override_settings(API_USER_AGENT="Purple Static Tests/1.0")
class MusicBrainzClientTests(SimpleTestCase):
    def create_client(self, handler):
        transport = httpx.MockTransport(handler)
        real_client = httpx.Client

        with patch(
            "toplists.services.musicbrainz.httpx.Client",
            side_effect=lambda **kwargs: real_client(
                **kwargs,
                transport=transport,
            ),
        ):
            client = MusicBrainzClient()

        self.addCleanup(client.close)

        return client

    def test_search_release_groups_returns_response(self):
        def handler(request):
            self.assertEqual(request.url.path, "/ws/2/release-group")
            self.assertEqual(
                request.url.params["query"],
                "release:Loveless",
            )
            self.assertEqual(request.url.params["fmt"], "json")
            self.assertEqual(request.url.params["limit"], "10")

            self.assertEqual(
                request.headers["User-Agent"],
                "Purple Static Tests/1.0",
            )
            self.assertEqual(
                request.headers["Accept"],
                "application/json",
            )

            return httpx.Response(
                200,
                json={
                    "count": 1,
                    "offset": 0,
                    "release-groups": [
                        {
                            "id": "12345678-1234-1234-1234-123456789012",
                            "title": "Loveless",
                            "first-release-date": "1991-11-04",
                            "artist-credit": [
                                {
                                    "name": "My Bloody Valentine",
                                    "artist": {
                                        "id": "abcdefgh-1234-1234-1234-123456789012",
                                        "name": "My Bloody Valentine",
                                    },
                                    "joinphrase": "",
                                }
                            ],
                        }
                    ],
                },
            )

        client = self.create_client(handler)

        response = client.search_release_groups("release:Loveless")

        self.assertEqual(response.count, 1)
        self.assertEqual(response.offset, 0)
        self.assertEqual(response.release_groups[0].title, "Loveless")
        self.assertEqual(response.release_groups[0].release_year, 1991)

    def test_get_release_group_returns_release_group(self):
        release_group_id = "12345678-1234-1234-1234-123456789012"

        def handler(request):
            self.assertEqual(
                request.url.path,
                f"/ws/2/release-group/{release_group_id}",
            )
            self.assertEqual(request.url.params["fmt"], "json")
            self.assertEqual(
                request.url.params["inc"],
                "artist-credits",
            )

            return httpx.Response(
                200,
                json={
                    "id": release_group_id,
                    "title": "Loveless",
                    "first-release-date": "1991-11-04",
                    "artist-credit": [
                        {
                            "name": "My Bloody Valentine",
                            "artist": {
                                "id": "abcdefgh-1234-1234-1234-123456789012",
                                "name": "My Bloody Valentine",
                            },
                            "joinphrase": "",
                        }
                    ],
                },
            )

        client = self.create_client(handler)

        release_group = client.get_release_group(release_group_id)

        self.assertEqual(release_group.id, release_group_id)
        self.assertEqual(release_group.title, "Loveless")
        self.assertEqual(release_group.release_year, 1991)
        self.assertEqual(
            release_group.artist_name,
            "My Bloody Valentine",
        )

    def test_search_release_groups_raises_http_error(self):
        def handler(request):
            return httpx.Response(
                503,
                request=request,
            )

        client = self.create_client(handler)

        with self.assertRaises(httpx.HTTPStatusError):
            client.search_release_groups("Loveless")

    def test_get_release_group_raises_http_error(self):
        def handler(request):
            return httpx.Response(
                404,
                request=request,
            )

        client = self.create_client(handler)

        with self.assertRaises(httpx.HTTPStatusError):
            client.get_release_group("invalid-id")

    def test_context_manager_closes_client(self):
        def handler(request):
            return httpx.Response(200, request=request)

        client = self.create_client(handler)
        http_client = client.client

        with client as musicbrainz:
            self.assertIs(musicbrainz, client)

        self.assertTrue(http_client.is_closed)


class CoverArtArchiveTests(SimpleTestCase):
    RELEASE_GROUP_ID = "12345678-1234-1234-1234-123456789012"
    COVER_ART_URL = (
        f"https://coverartarchive.org/release-group/{RELEASE_GROUP_ID}"
    )

    # No create_client method here because the cover art archive only uses httpx.get,
    # so we can just patch that directly.
    def setUp(self):
        self.musicbrainz_client = MusicBrainzClient()
        self.addCleanup(self.musicbrainz_client.close)

    @override_settings(API_USER_AGENT="Purple Static Tests/1.0")
    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_returns_front_500_thumbnail(self, mock_get):
        mock_get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", self.COVER_ART_URL),
            json={
                "images": [
                    {
                        "front": False,
                        "image": "https://example.com/back.jpg",
                    },
                    {
                        "front": True,
                        "image": "https://example.com/front.jpg",
                        "thumbnails": {
                            "500": "https://example.com/front-500.jpg",
                        },
                    },
                ],
            },
        )

        result = self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)

        self.assertEqual(
            result,
            "https://example.com/front-500.jpg",
        )

        mock_get.assert_called_once_with(
            self.COVER_ART_URL,
            headers={
                "User-Agent": "Purple Static Tests/1.0",
                "Accept": "application/json",
            },
            timeout=10,
            follow_redirects=True,
        )

    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_falls_back_to_original_image(self, mock_get):
        mock_get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", self.COVER_ART_URL),
            json={
                "images": [
                    {
                        "front": True,
                        "image": "https://example.com/front.jpg",
                        "thumbnails": {},
                    },
                ],
            },
        )

        result = self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)

        self.assertEqual(result, "https://example.com/front.jpg")

    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_returns_none_when_no_front_cover(
        self,
        mock_get,
    ):
        mock_get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", self.COVER_ART_URL),
            json={
                "images": [
                    {
                        "front": False,
                        "image": "https://example.com/back.jpg",
                    },
                ],
            },
        )

        result = self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)

        self.assertIsNone(result)

    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_returns_none_when_no_images(self, mock_get):
        mock_get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", self.COVER_ART_URL),
            json={"images": []},
        )

        result = self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)

        self.assertIsNone(result)

    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_returns_none_for_404(self, mock_get):
        mock_get.return_value = httpx.Response(
            404,
            request=httpx.Request("GET", self.COVER_ART_URL),
        )

        result = self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)

        self.assertIsNone(result)

    @patch("toplists.services.musicbrainz.httpx.get")
    def test_get_cover_art_url_raises_other_http_errors(self, mock_get):
        mock_get.return_value = httpx.Response(
            503,
            request=httpx.Request("GET", self.COVER_ART_URL),
        )

        with self.assertRaises(httpx.HTTPStatusError):
            self.musicbrainz_client.get_cover_art_url(self.RELEASE_GROUP_ID)