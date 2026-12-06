from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from market import api, views

urlpatterns = [
    # Storefront
    path("", views.home, name="home"),
    path("c/<slug:slug>/", views.category, name="category"),
    path("p/<int:pk>/", views.product, name="product"),
    path("p/<int:pk>/buy/", views.buy, name="buy"),
    path("latest.json", views.latest, name="latest"),
    path("seller/", views.seller, name="seller"),
    path("credits/", views.credits, name="credits"),
    path("files/<path:name>", views.stored_file, name="stored_file"),
    path("demo/reset/", views.demo_reset, name="demo_reset"),
    path("admin/", admin.site.urls),
    # Seller API (used by the Ayt-Sot bot)
    path("api/v1/me", api.me),
    path("api/v1/categories", api.categories),
    path("api/v1/products", api.products),
    path("api/v1/products/<int:pk>", api.product_detail),
    path("api/v1/orders", api.orders),
    path("api/v1/analytics", api.analytics_view),
    path("api/v1/market/similar", api.market_similar),
    # Uploaded photos (served by Django: fine for a demo)
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
