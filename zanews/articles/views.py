from zoneinfo import ZoneInfo

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.views import generic
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.permissions import DjangoModelPermissionsOrAnonReadOnly

from . import models
from .filters import FullTextSearchFilter
from .pagination import ArticlePagination
from .serializers import ArticleSerializer, PublicationSerializer


COVERAGE_TIMEZONE = ZoneInfo("Africa/Johannesburg")


def get_coverage_data():
    """Return article counts grouped by publication and South African month."""
    rows = (
        models.Article.objects.annotate(
            month=TruncMonth("published_at", tzinfo=COVERAGE_TIMEZONE),
        )
        .values("publication__name", "publication__slug", "month")
        .annotate(count=Count("id"))
        .order_by("publication__name", "month")
    )
    publications = {}
    for row in rows:
        slug = row["publication__slug"]
        publication = publications.setdefault(
            slug,
            {
                "name": row["publication__name"],
                "slug": slug,
                "counts": {},
            },
        )
        month = row["month"].astimezone(COVERAGE_TIMEZONE).strftime("%Y-%m")
        publication["counts"][month] = row["count"]

    return {
        "source": "zanews database",
        "articleCount": models.Article.objects.count(),
        "timezone": "Africa/Johannesburg",
        "publications": list(publications.values()),
    }


class CoverageView(generic.TemplateView):
    template_name = "coverage.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["coverage_data"] = get_coverage_data()
        return context


class Index(generic.TemplateView):
    template_name = "articles/index.html"


class PublicationViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows users to be viewed or edited.
    """

    permission_classes = [DjangoModelPermissionsOrAnonReadOnly]
    queryset = models.Publication.objects.all()
    serializer_class = PublicationSerializer
    lookup_field = "slug"
    lookup_url_kwarg = "slug"


class ArticleViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows groups to be viewed or edited.
    """

    permission_classes = [DjangoModelPermissionsOrAnonReadOnly]
    queryset = models.Article.objects.all()
    serializer_class = ArticleSerializer
    pagination_class = ArticlePagination
    filter_backends = [DjangoFilterBackend, FullTextSearchFilter]
