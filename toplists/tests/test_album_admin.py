
"""Tests for the Toplists album admin."""

from unittest.mock import patch
from urllib.parse import urlencode

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from toplists.models import Album
from toplists.services.musicbrainz import (
    MusicBrainzReleaseGroup,
    MusicBrainzSearchResponse,
)


MUSICBRAINZ_ID = "12345678-1234-5678-1234-567812345678"


def musicbrainz_release_group_data_factory(**overrides):
    """Return raw MusicBrainz release group data for tests."""
    data = {
        "id": MUSICBRAINZ_ID,
        "title": "Test Album",
        "first-release-date": "2025-01-01",
        "artist-credit": [
            {
                "artist": {
                    "id": "87654321-4321-8765-4321-876543218765",
                    "name": "Test Artist",
                },
                "name": "Test Artist",
                "joinphrase": "",
            }
        ],
    }
    data.update(overrides)
    return data


def make_musicbrainz_release_group(**overrides):
    """Return a validated MusicBrainz release group."""
    return MusicBrainzReleaseGroup.model_validate(
        musicbrainz_release_group_data_factory(**overrides)
    )


class AlbumAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.superuser = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(self.superuser)

        self.search_url = reverse(
            "admin:toplists_album_musicbrainz_search"
        )
        self.import_url = reverse(
            "admin:toplists_album_musicbrainz_import"
        )
        self.preview_url = reverse(
            "admin:toplists_album_musicbrainz_preview",
            args=[MUSICBRAINZ_ID],
        )

    @patch("toplists.admin.MusicBrainzClient")
    def test_musicbrainz_search_returns_results(self, mock_client):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.search_release_groups.return_value = (
            MusicBrainzSearchResponse.model_validate(
                {
                    "count": 1,
                    "offset": 0,
                    "release-groups": [
                        musicbrainz_release_group_data_factory()
                    ],
                }
            )
        )

        response = self.client.get(
            self.search_url,
            {"album_query": "Test Album"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Album")
        mock_musicbrainz.search_release_groups.assert_called_once_with(
            "Test Album"
        )

    @patch("toplists.admin.MusicBrainzClient")
    def test_musicbrainz_search_handles_api_error(self, mock_client):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.search_release_groups.side_effect = (
            httpx.HTTPError("Connection failed")
        )

        response = self.client.get(
            self.search_url,
            {"album_query": "Test Album"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MusicBrainz search failed")

    @patch("toplists.admin.MusicBrainzClient")
    def test_musicbrainz_preview_displays_album(self, mock_client):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.get_release_group.return_value = (
            make_musicbrainz_release_group()
        )
        mock_musicbrainz.get_cover_art_url.return_value = (
            "https://example.com/cover.jpg"
        )

        response = self.client.get(self.preview_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Album")
        self.assertContains(response, "Test Artist")

        mock_musicbrainz.get_release_group.assert_called_once_with(
            MUSICBRAINZ_ID
        )
        mock_musicbrainz.get_cover_art_url.assert_called_once_with(
            MUSICBRAINZ_ID
        )

        session = self.client.session
        preview_data = session[
            f"musicbrainz_preview_{MUSICBRAINZ_ID}"
        ]

        self.assertEqual(preview_data["title"], "Test Album")
        self.assertEqual(preview_data["artist"], "Test Artist")
        self.assertEqual(preview_data["release_year"], 2025)
        self.assertEqual(
            preview_data["cover_art_path"],
            "https://example.com/cover.jpg",
        )

    @patch("toplists.admin.MusicBrainzClient")
    def test_musicbrainz_preview_handles_api_error(self, mock_client):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.get_release_group.side_effect = (
            httpx.HTTPError("Connection failed")
        )

        response = self.client.get(self.preview_url)

        self.assertRedirects(response, self.search_url)

    @patch("toplists.admin.MusicBrainzClient")
    def test_import_creates_album_from_cached_preview(self, mock_client):
        session = self.client.session
        session[f"musicbrainz_preview_{MUSICBRAINZ_ID}"] = {
            "musicbrainz_id": MUSICBRAINZ_ID,
            "title": "Test Album",
            "artist": "Test Artist",
            "release_year": 2025,
            "cover_art_path": "https://example.com/cover.jpg",
        }
        session.save()

        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": MUSICBRAINZ_ID},
        )

        album = Album.objects.get(musicbrainz_id=MUSICBRAINZ_ID)

        self.assertEqual(album.title, "Test Album")
        self.assertEqual(album.artist, "Test Artist")
        self.assertEqual(album.release_year, 2025)
        self.assertEqual(
            album.cover_art_path,
            "https://example.com/cover.jpg",
        )
        self.assertRedirects(
            response,
            reverse("admin:toplists_album_change", args=[album.pk]),
        )

        # Cached preview data means no API client is needed.
        mock_client.assert_not_called()

        self.assertNotIn(
            f"musicbrainz_preview_{MUSICBRAINZ_ID}",
            self.client.session,
        )

    @patch("toplists.admin.MusicBrainzClient")
    def test_import_fetches_album_without_cached_preview(self, mock_client):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.get_release_group.return_value = (
            make_musicbrainz_release_group()
        )
        mock_musicbrainz.get_cover_art_url.return_value = (
            "https://example.com/cover.jpg"
        )

        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": MUSICBRAINZ_ID},
        )

        album = Album.objects.get(musicbrainz_id=MUSICBRAINZ_ID)

        self.assertEqual(album.title, "Test Album")
        self.assertEqual(album.artist, "Test Artist")
        self.assertEqual(album.release_year, 2025)

        self.assertRedirects(
            response,
            reverse("admin:toplists_album_change", args=[album.pk]),
        )

        mock_musicbrainz.get_release_group.assert_called_once_with(
            MUSICBRAINZ_ID
        )
        mock_musicbrainz.get_cover_art_url.assert_called_once_with(
            MUSICBRAINZ_ID
        )

    @patch("toplists.admin.MusicBrainzClient")
    def test_import_updates_existing_album(self, mock_client):
        album = Album.objects.create(
            title="Old Title",
            artist="Old Artist",
            release_year=2020,
            musicbrainz_id=MUSICBRAINZ_ID,
        )

        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.get_release_group.return_value = (
            make_musicbrainz_release_group(title="Updated Album")
        )
        mock_musicbrainz.get_cover_art_url.return_value = None

        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": MUSICBRAINZ_ID},
        )

        album.refresh_from_db()

        self.assertEqual(album.title, "Updated Album")
        self.assertEqual(album.artist, "Test Artist")
        self.assertEqual(album.release_year, 2025)
        self.assertEqual(album.cover_art_path, "")
        self.assertEqual(Album.objects.count(), 1)

        self.assertRedirects(
            response,
            reverse("admin:toplists_album_change", args=[album.pk]),
        )

    def test_import_rejects_invalid_musicbrainz_id(self):
        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": "not-a-uuid"},
        )

        self.assertRedirects(response, self.search_url)
        self.assertEqual(Album.objects.count(), 0)

    def test_import_redirects_to_manual_creation_without_release_year(self):
        session = self.client.session
        session[f"musicbrainz_preview_{MUSICBRAINZ_ID}"] = {
            "musicbrainz_id": MUSICBRAINZ_ID,
            "title": "Test Album",
            "artist": "Test Artist",
            "release_year": None,
            "cover_art_path": "https://example.com/cover.jpg",
        }
        session.save()

        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": MUSICBRAINZ_ID},
        )

        query_params = urlencode(
            {
                "musicbrainz_id": MUSICBRAINZ_ID,
                "title": "Test Album",
                "artist": "Test Artist",
                "cover_art_path": "https://example.com/cover.jpg",
            }
        )

        self.assertRedirects(
            response,
            f"{reverse('admin:toplists_album_add')}?{query_params}",
        )
        self.assertEqual(Album.objects.count(), 0)

    @patch("toplists.admin.MusicBrainzClient")
    def test_import_handles_api_error_without_cached_preview(
        self,
        mock_client,
    ):
        mock_musicbrainz = (
            mock_client.return_value.__enter__.return_value
        )
        mock_musicbrainz.get_release_group.side_effect = (
            httpx.HTTPError("Connection failed")
        )

        response = self.client.post(
            self.import_url,
            {"musicbrainz_id": MUSICBRAINZ_ID},
        )

        self.assertRedirects(response, self.search_url)
        self.assertEqual(Album.objects.count(), 0)