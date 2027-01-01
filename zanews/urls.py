from django.contrib import admin
from django.urls import include, path

from .articles.urls import api_router
from .articles.views import CoverageView

urlpatterns = [
    path("", CoverageView.as_view(), name="index"),
    path("articles", include("zanews.articles.urls"),),
    path("coverage/", CoverageView.as_view(), name="coverage"),
    path("api/", include(api_router.urls)),
    path("api-auth/", include("rest_framework.urls", namespace="rest_framework")),
    path("admin/", admin.site.urls),
]
