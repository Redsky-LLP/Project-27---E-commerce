from django.urls import path

from . import delivery_views, import_views, stock_views, views

urlpatterns = [
    path("", views.index, name="merchant-catalogue"),
    path("delivery/", delivery_views.index, name="merchant-delivery"),
    path("delivery/add/", delivery_views.command, name="merchant-delivery-create"),
    path("delivery/<int:rule_id>/edit/", delivery_views.command, name="merchant-delivery-edit"),
    path("delivery/<int:rule_id>/history/", delivery_views.history, name="merchant-delivery-history"),
    path("stock/", stock_views.index, name="merchant-stock"),
    path("stock/<int:variant_id>/", stock_views.history, name="merchant-stock-history"),
    path("stock/<int:variant_id>/adjust/", stock_views.adjust, name="merchant-stock-adjust"),
    path("import/", import_views.index, name="merchant-import"),
    path("import/<uuid:batch_id>/", import_views.detail, name="merchant-import-detail"),
    path("import/<uuid:batch_id>/commit/", import_views.commit, name="merchant-import-commit"),
    path("import/<uuid:batch_id>/rows.csv", import_views.row_report, name="merchant-import-rows"),
    path("command/<str:action>/", views.command, name="merchant-catalogue-create"),
    path("command/<str:action>/<int:target_id>/", views.command, name="merchant-catalogue-edit"),
    path("result/<uuid:operation_id>/", views.result, name="merchant-catalogue-result"),
    path("media/<int:media_id>/image/", views.image, name="merchant-catalogue-image"),
]
