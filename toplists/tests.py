"""
Tests for the Top Lists app models.
"""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from toplists.models import (
    Album,
    AlbumTopListEntry,
    Movie,
    MovieGrouping,
    MovieTopListEntry,
)


class MovieModelTests(TestCase):
    def setUp(self):
        self.movie = Movie.objects.create(
            title="Blade Runner",
            release_year=1982,
            poster_path="/blade-runner.jpg",
            tmdb_id=78,
        )

    def test_str_returns_title(self):
        self.assertEqual(str(self.movie), "Blade Runner")

    def test_personal_ranking_url(self):
        expected_url = reverse(
            "rankings:movie",
            kwargs={"pk": self.movie.pk},
        )
        self.assertEqual(self.movie.personal_ranking_url, expected_url)


class MovieGroupingModelTests(TestCase):
    def setUp(self):
        self.first_movie = Movie.objects.create(
            title="Kill Bill: Volume 1",
            release_year=2003,
        )
        self.second_movie = Movie.objects.create(
            title="Kill Bill: Volume 2",
            release_year=2004,
        )
        self.third_movie = Movie.objects.create(
            title="Kill Bill: The Whole Bloody Affair",
            release_year=2006,
        )

        self.grouping = MovieGrouping.objects.create(
            display_name="Kill Bill",
        )

    def test_display_name_is_used_for_str(self):
        self.grouping.movies.add(self.first_movie)

        self.assertEqual(str(self.grouping), "Kill Bill")

    def test_str_uses_movie_titles_without_display_name(self):
        grouping = MovieGrouping.objects.create()
        grouping.movies.add(self.first_movie, self.second_movie)

        self.assertEqual(
            str(grouping),
            "Kill Bill: Volume 1, Kill Bill: Volume 2",
        )

    def test_display_release_years_returns_empty_string_without_movies(self):
        self.assertEqual(self.grouping.display_release_years, "")

    def test_display_release_years_returns_single_year(self):
        self.grouping.movies.add(self.first_movie)

        self.assertEqual(self.grouping.display_release_years, "2003")

    def test_display_release_years_returns_two_years(self):
        self.grouping.movies.add(
            self.first_movie,
            self.second_movie,
        )

        self.assertEqual(self.grouping.display_release_years, "2003 & 2004")

    def test_display_release_years_returns_year_range(self):
        self.grouping.movies.add(
            self.third_movie,
            self.first_movie,
            self.second_movie,
        )

        self.assertEqual(self.grouping.display_release_years, "2003–2006")


class MovieTopListEntryModelTests(TestCase):
    def setUp(self):
        self.movie = Movie.objects.create(
            title="Redline",
            release_year=2009,
        )

        self.grouping = MovieGrouping.objects.create(
            display_name="Kill Bill",
        )

    def test_str_returns_rank_and_movie(self):
        entry = MovieTopListEntry.objects.create(
            rank=1,
            movie=self.movie,
        )

        self.assertEqual(str(entry), "#1 - Redline")

    def test_str_returns_rank_and_grouping(self):
        entry = MovieTopListEntry.objects.create(
            rank=2,
            grouping=self.grouping,
        )

        self.assertEqual(str(entry), "#2 - Kill Bill")

    def test_movie_entry_can_be_created(self):
        entry = MovieTopListEntry.objects.create(
            rank=1,
            movie=self.movie,
        )

        self.assertEqual(entry.movie, self.movie)
        self.assertIsNone(entry.grouping)

    def test_grouping_entry_can_be_created(self):
        entry = MovieTopListEntry.objects.create(
            rank=1,
            grouping=self.grouping,
        )

        self.assertEqual(entry.grouping, self.grouping)
        self.assertIsNone(entry.movie)

    def test_entry_requires_exactly_one_entity(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MovieTopListEntry.objects.create(rank=1)

    def test_entry_cannot_have_both_movie_and_grouping(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MovieTopListEntry.objects.create(
                    rank=1,
                    movie=self.movie,
                    grouping=self.grouping,
                )

    def test_rank_must_be_unique(self):
        MovieTopListEntry.objects.create(
            rank=1,
            movie=self.movie,
        )

        another_movie = Movie.objects.create(
            title="The Social Network",
            release_year=2010,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MovieTopListEntry.objects.create(
                    rank=1,
                    movie=another_movie,
                )

    def test_entries_are_ordered_by_rank(self):
        another_movie = Movie.objects.create(
            title="Jaws",
            release_year=1975,
        )

        MovieTopListEntry.objects.create(
            rank=2,
            movie=another_movie,
        )
        MovieTopListEntry.objects.create(
            rank=1,
            movie=self.movie,
        )

        entries = list(MovieTopListEntry.objects.all())

        self.assertEqual(
            [entry.rank for entry in entries],
            [1, 2],
        )

    def test_deleting_movie_deletes_entry(self):
        entry = MovieTopListEntry.objects.create(
            rank=1,
            movie=self.movie,
        )

        self.movie.delete()

        self.assertFalse(
            MovieTopListEntry.objects.filter(pk=entry.pk).exists()
        )

    def test_deleting_grouping_deletes_entry(self):
        entry = MovieTopListEntry.objects.create(
            rank=1,
            grouping=self.grouping,
        )

        self.grouping.delete()

        self.assertFalse(
            MovieTopListEntry.objects.filter(pk=entry.pk).exists()
        )


class AlbumModelTests(TestCase):
    def setUp(self):
        self.album = Album.objects.create(
            title="Discovery",
            artist="Daft Punk",
            release_year=2001,
            cover_art_path="/discovery.jpg",
        )

    def test_str_returns_title_and_artist(self):
        self.assertEqual(
            str(self.album),
            "Discovery by Daft Punk",
        )


class AlbumTopListEntryModelTests(TestCase):
    def setUp(self):
        self.album = Album.objects.create(
            title="Loveless",
            artist="My Bloody Valentine",
            release_year=1991,
        )

    def test_str_returns_rank_and_album(self):
        entry = AlbumTopListEntry.objects.create(
            rank=1,
            album=self.album,
        )

        self.assertEqual(
            str(entry),
            "#1 - Loveless by My Bloody Valentine",
        )

    def test_rank_must_be_unique(self):
        AlbumTopListEntry.objects.create(
            rank=1,
            album=self.album,
        )

        another_album = Album.objects.create(
            title="Disintegration",
            artist="The Cure",
            release_year=1989,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AlbumTopListEntry.objects.create(
                    rank=1,
                    album=another_album,
                )

    def test_album_can_only_have_one_toplist_entry(self):
        AlbumTopListEntry.objects.create(
            rank=1,
            album=self.album,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AlbumTopListEntry.objects.create(
                    rank=2,
                    album=self.album,
                )

    def test_entries_are_ordered_by_rank(self):
        another_album = Album.objects.create(
            title="Wish You Were Here",
            artist="Pink Floyd",
            release_year=1975,
        )

        AlbumTopListEntry.objects.create(
            rank=2,
            album=another_album,
        )
        AlbumTopListEntry.objects.create(
            rank=1,
            album=self.album,
        )

        entries = list(AlbumTopListEntry.objects.all())

        self.assertEqual(
            [entry.rank for entry in entries],
            [1, 2],
        )

    def test_deleting_album_deletes_entry(self):
        entry = AlbumTopListEntry.objects.create(
            rank=1,
            album=self.album,
        )

        self.album.delete()

        self.assertFalse(
            AlbumTopListEntry.objects.filter(pk=entry.pk).exists()
        )