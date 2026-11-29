"""
Views for the Rankings app.
"""
from django.db.models import Max, F
from django.shortcuts import render, get_object_or_404

from toplists.models import Movie

def index(request):
    movies = (
        Movie.objects
        .filter(watches__isnull=False)
        .distinct()
        .annotate(last_watched=Max("watches__watched_date"))
        .order_by(
            F("last_watched").desc(nulls_last=True),
            "title",
        )
    )

    return render(
        request,
        "rankings/index.html",
        {"movies": movies},
    )


def movie(request, pk):
    movie = get_object_or_404(Movie, pk=pk)

    watches = movie.watches.order_by(
        F("watched_date").desc(nulls_last=True)
    )

    evaluation = getattr(movie, "evaluation", None)

    category_ratings = (
        evaluation.category_ratings
        .select_related("category")
        .order_by("category__sort_order")
        if evaluation
        else []
    )

    return render(
        request,
        "rankings/movie.html",
        {
            "movie": movie,
            "watches": watches,
            "evaluation": evaluation,
            "category_ratings": category_ratings,
        },
    )