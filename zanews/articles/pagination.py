from datetime import date, datetime, time, timedelta, timezone as datetime_timezone

from django.db.models import Count
from django.db.models.functions import TruncDate
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response


UTC = datetime_timezone.utc


class ArticlePagination(LimitOffsetPagination):
    """Keep legacy limit/offset pagination, or paginate by UTC date windows."""

    default_days = 100
    max_days = 100
    max_articles = 500
    # Grow sparse scans geometrically without making dense scans expensive.
    chunk_days = 31
    max_chunk_days = 366
    date_window = False

    def paginate_queryset(self, queryset, request, view=None):
        self.request = request
        self.date_window = any(
            key in request.query_params for key in ("before", "days")
        )
        if not self.date_window:
            return super().paginate_queryset(queryset, request, view)

        self.days = self._parse_days(request.query_params.get("days"))
        before = self._parse_before(request.query_params.get("before"))
        self._next_before = None
        queryset = queryset.order_by()

        earliest = self._published_boundary(queryset, earliest=True)
        latest = self._published_boundary(queryset, earliest=False)
        if earliest is None:
            return []

        earliest_day = earliest.astimezone(UTC).date()
        latest_day = latest.astimezone(UTC).date()
        upper_day = latest_day + timedelta(days=1)
        if before is not None:
            upper_day = min(before, upper_day)
        if upper_day <= earliest_day:
            return []

        selected_days, scan_complete = self._select_days(
            queryset, earliest_day, upper_day
        )
        if not selected_days:
            return []

        newest_day = selected_days[0][0]
        oldest_day = selected_days[-1][0]
        page = list(
            queryset.filter(
                published_at__gte=self._start_of_day(oldest_day),
                published_at__lt=self._start_of_day(
                    newest_day + timedelta(days=1)
                ),
            )
            .select_related("publication")
            .only(
                "id",
                "byline",
                "published_at",
                "retrieved_at",
                "spider_name",
                "title",
                "published_url",
                "publication__slug",
            )
            .order_by("-published_at", "-id")
        )

        if not scan_complete and self._has_older_matches(queryset, oldest_day):
            self._next_before = oldest_day
        return page

    def get_paginated_response(self, data):
        if not self.date_window:
            return super().get_paginated_response(data)
        next_url = None
        if self._next_before is not None:
            params = self.request.query_params.copy()
            params.pop("limit", None)
            params.pop("offset", None)
            params["before"] = self._next_before.isoformat()
            params["days"] = str(self.days)
            next_url = self.request.build_absolute_uri(
                f"{self.request.path}?{params.urlencode()}"
            )
        return Response(
            {"next": next_url, "previous": None, "results": data}
        )

    def _select_days(self, queryset, earliest_day, upper_day):
        """Return newest (day, count) pairs and whether history was exhausted."""
        selected = []
        article_count = 0
        scan_complete = True
        chunk_end = upper_day
        chunk_days = self.chunk_days

        while chunk_end > earliest_day:
            chunk_start = max(
                earliest_day, chunk_end - timedelta(days=chunk_days)
            )
            rows = (
                queryset.filter(
                    published_at__gte=self._start_of_day(chunk_start),
                    published_at__lt=self._start_of_day(chunk_end),
                )
                .annotate(
                    publication_date=TruncDate("published_at", tzinfo=UTC)
                )
                .values("publication_date")
                .annotate(article_count=Count("id"))
                .order_by("-publication_date")
            )

            stop = False
            for row in rows:
                day = row["publication_date"]
                count = row["article_count"]
                if len(selected) >= self.days or article_count == self.max_articles:
                    stop = True
                    break
                if article_count + count > self.max_articles:
                    if not selected:
                        raise ValidationError(
                            "One UTC publication date has more than "
                            f"{self.max_articles} matching articles, so it cannot "
                            "be returned without splitting the day."
                        )
                    stop = True
                    break
                selected.append((day, count))
                article_count += count

            if stop:
                scan_complete = False
                break
            chunk_end = chunk_start
            chunk_days = min(chunk_days * 2, self.max_chunk_days)
            if chunk_end > earliest_day and not queryset.filter(
                published_at__lt=self._start_of_day(chunk_end)
            ).exists():
                break

        return selected, scan_complete

    def _has_older_matches(self, queryset, oldest_day):
        return queryset.filter(
            published_at__lt=self._start_of_day(oldest_day)
        ).exists()

    @staticmethod
    def _published_boundary(queryset, earliest):
        ordering = "published_at" if earliest else "-published_at"
        return (
            queryset.model._base_manager.order_by(ordering)
            .values_list("published_at", flat=True)
            .first()
        )

    @staticmethod
    def _start_of_day(day):
        return datetime.combine(day, time.min, tzinfo=UTC)

    @classmethod
    def _parse_days(cls, value):
        if value is None:
            return cls.default_days
        try:
            days = int(value)
        except (TypeError, ValueError):
            raise ValidationError({"days": "Enter a whole number of days."})
        if days < 1:
            raise ValidationError({"days": "Must be at least 1."})
        return min(days, cls.max_days)

    @staticmethod
    def _parse_before(value):
        if value is None:
            return None
        try:
            parsed = date.fromisoformat(value)
        except (TypeError, ValueError):
            raise ValidationError({"before": "Use a date in YYYY-MM-DD format."})
        if parsed.isoformat() != value:
            raise ValidationError({"before": "Use a date in YYYY-MM-DD format."})
        return parsed
