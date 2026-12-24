"""P02 storefront URLs, separate from the P01 merchant URL namespace."""
from django.urls import path

from . import cart_views, public_views

app_name = "storefront"

urlpatterns = [
    path("", public_views.home, name="home"),
    path("categories/", public_views.categories, name="categories"),
    path("categories/<slug:slug>/", public_views.category_detail, name="category"),
    path("collections/", public_views.collections, name="collections"),
    path("collections/<slug:slug>/", public_views.collection_detail, name="collection"),
    path("products/", public_views.products, name="products"),
    path("products/<slug:slug>/", public_views.product_detail, name="product"),
    path("products/<slug:slug>/delivery/", public_views.check_delivery, name="check-delivery"),
    path("products/<slug:slug>/cart-intent/", public_views.add_cart_intent, name="add-cart-intent"),
    path("products/<slug:slug>/cart-add/", cart_views.add, name="cart-add"),
    path("cart/", cart_views.cart, name="cart"),
    path("cart/change/", cart_views.change, name="cart-change"),
    path("cart/quote/", cart_views.quote, name="cart-quote"),
    path("cart/reservation/", cart_views.reservation, name="cart-reservation"),
    path("cart-intent/", public_views.cart_intent, name="cart-intent"),
    path("media/<slug:product_slug>/<str:storage_key>/", public_views.product_image, name="product-image"),
]
