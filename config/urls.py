from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

from accounts.views import merchant_entry, merchant_roles
from catalogue.public_views import sitemap
from preview import views

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("health/live/", views.live, name="live"),
    path("health/ready/", views.ready, name="ready"),
    path("merchant/login/", LoginView.as_view(
        template_name="accounts/login.html",
    ), name="merchant-login"),
    path("merchant/logout/", LogoutView.as_view(), name="merchant-logout"),
    path("merchant/", merchant_entry, name="merchant-entry"),
    path("merchant/roles/", merchant_roles, name="merchant-roles"),
    path("merchant/catalogue/", include("catalogue.urls")),
    path("shop/", include("catalogue.public_urls")),
    path("sitemap.xml", sitemap, name="storefront-sitemap"),
]
