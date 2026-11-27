from django.urls import path

from .views import (
    ProductDetailView,
    ProductListView,
    cart_add,
    cart_detail,
    cart_remove,
    cart_update,
    checkout,
    order_confirmation,
)

urlpatterns = [
    path("", ProductListView.as_view(), name="product_list"),
    path("products/<int:pk>/", ProductDetailView.as_view(), name="product_detail"),
    path("cart/", cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", cart_remove, name="cart_remove"),
    path("checkout/", checkout, name="checkout"),
    path("orders/<int:pk>/", order_confirmation, name="order_confirmation"),
]
