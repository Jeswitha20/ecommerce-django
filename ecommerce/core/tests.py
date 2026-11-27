from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, OrderItem, Product

User = get_user_model()


class ShopFlowTests(TestCase):
    def setUp(self):
        self.vendor = User.objects.create_user(
            username="vendor",
            password="vendor-pass-123",
            is_vendor=True,
        )
        self.customer = User.objects.create_user(
            username="customer",
            password="customer-pass-123",
        )
        self.category = Category.objects.create(name="Coffee")
        self.product = Product.objects.create(
            category=self.category,
            vendor=self.vendor,
            name="House Blend",
            description="Daily coffee",
            price=Decimal("12.50"),
            stock=5,
        )

    def test_custom_user_defaults_is_vendor_false(self):
        self.assertFalse(self.customer.is_vendor)
        self.assertTrue(self.vendor.is_vendor)

    def test_anonymous_cart_totals_and_checkout_requires_login(self):
        add_url = reverse("cart_add", args=[self.product.pk])
        self.client.post(add_url, {"quantity": 2})
        cart_response = self.client.get(reverse("cart_detail"))
        self.assertContains(cart_response, "House Blend")
        self.assertContains(cart_response, "25.00")
        self.assertEqual(self.client.session["cart"], {str(self.product.pk): 2})

        checkout = self.client.get(reverse("checkout"))
        self.assertEqual(checkout.status_code, 302)
        self.assertIn(reverse("login"), checkout.url)

    def test_checkout_creates_order_and_clears_cart(self):
        self.client.post(reverse("cart_add", args=[self.product.pk]), {"quantity": 2})
        self.client.login(username="customer", password="customer-pass-123")
        response = self.client.post(reverse("checkout"))
        order = Order.objects.get()
        self.assertRedirects(response, reverse("order_confirmation", args=[order.pk]))
        self.assertEqual(order.customer, self.customer)
        self.assertEqual(order.total_price, Decimal("25.00"))
        self.assertEqual(order.status, Order.Status.PENDING)
        item = OrderItem.objects.get(order=order)
        self.assertEqual(item.product, self.product)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.price, Decimal("12.50"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.client.session["cart"], {})

        confirmation = self.client.get(reverse("order_confirmation", args=[order.pk]))
        self.assertContains(confirmation, "House Blend")
        self.assertContains(confirmation, "25.00")

    def test_checkout_rejects_quantity_above_stock(self):
        session = self.client.session
        session["cart"] = {str(self.product.pk): 9}
        session.save()
        self.client.login(username="customer", password="customer-pass-123")
        response = self.client.post(reverse("checkout"), follow=True)
        self.assertContains(response, "left in stock")
        self.assertEqual(Order.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_product_list_loads_vendor_and_category_without_extra_queries(self):
        Product.objects.create(
            category=self.category,
            vendor=self.vendor,
            name="Espresso",
            description="Short pull",
            price=Decimal("3.00"),
            stock=8,
        )
        # Categories sidebar, paginator count, product/vendor join, category prefetch.
        with self.assertNumQueries(4):
            response = self.client.get(reverse("product_list"))
            self.assertContains(response, "House Blend")
            self.assertContains(response, "vendor")
            self.assertContains(response, "Coffee")
