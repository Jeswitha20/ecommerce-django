from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection, transaction
from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import DetailView, ListView

from .forms import CartAddForm, CartUpdateForm
from .models import Category, Order, OrderItem, Product

CART_SESSION_KEY = "cart"


class CartError(Exception):
    """The session cart cannot be converted into an order."""


def _raw_cart(request):
    cart = request.session.get(CART_SESSION_KEY)
    if not isinstance(cart, dict):
        return {}
    return dict(cart)


def _save_cart(request, cart):
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True


def cart_contents(request):
    """Return cart line items and the total, dropping products that no longer exist."""
    raw = _raw_cart(request)
    cleaned = {}
    for key, value in raw.items():
        try:
            product_id = int(key)
            quantity = int(value)
        except (TypeError, ValueError):
            continue
        if product_id < 1 or quantity < 1:
            continue
        cleaned[product_id] = quantity

    products = (
        Product.objects.select_related("vendor")
        .prefetch_related("category")
        .filter(pk__in=cleaned)
    )
    product_map = {product.pk: product for product in products}

    items = []
    total = Decimal("0.00")
    removed_ids = []
    for product_id, quantity in cleaned.items():
        product = product_map.get(product_id)
        if product is None:
            removed_ids.append(product_id)
            continue
        line_total = (product.price * quantity).quantize(Decimal("0.01"))
        items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
                "exceeds_stock": quantity > product.stock,
            }
        )
        total += line_total

    items.sort(key=lambda item: item["product"].name.lower())
    stored = {str(item["product"].pk): item["quantity"] for item in items}
    if stored != raw:
        _save_cart(request, stored)
        if removed_ids:
            messages.info(
                request,
                "Some products are no longer available and were removed from your cart.",
            )
    return items, total.quantize(Decimal("0.01"))


def place_order(customer, cart):
    """Create an order from the session cart and decrement stock."""
    lines = []
    for key, raw_quantity in cart.items():
        try:
            product_id = int(key)
            quantity = int(raw_quantity)
        except (TypeError, ValueError) as exc:
            raise CartError("Your cart contains invalid data.") from exc
        if product_id < 1 or quantity < 1:
            raise CartError("Your cart contains an invalid quantity.")
        lines.append((product_id, quantity))

    if not lines:
        raise CartError("Your cart is empty.")

    product_ids = [product_id for product_id, _quantity in lines]
    with transaction.atomic():
        queryset = Product.objects.filter(pk__in=product_ids).order_by("pk")
        if connection.features.has_select_for_update:
            queryset = queryset.select_for_update()
        products = {product.pk: product for product in queryset}

        order_lines = []
        total = Decimal("0.00")
        for product_id, quantity in lines:
            product = products.get(product_id)
            if product is None:
                raise CartError("A product in your cart is no longer available.")
            if quantity > product.stock:
                raise CartError(
                    f"Only {product.stock} of {product.name} left in stock."
                )
            total += product.price * quantity
            order_lines.append((product, quantity, product.price))

        order = Order.objects.create(
            customer=customer,
            total_price=total.quantize(Decimal("0.01")),
            status=Order.Status.PENDING,
        )
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=unit_price,
                )
                for product, quantity, unit_price in order_lines
            ]
        )
        for product, quantity, _unit_price in order_lines:
            updated = Product.objects.filter(
                pk=product.pk,
                stock__gte=quantity,
            ).update(stock=F("stock") - quantity)
            if updated != 1:
                raise CartError(
                    f"Only {product.stock} of {product.name} left in stock."
                )
        return order


class ProductListView(ListView):
    model = Product
    context_object_name = "products"
    template_name = "core/product_list.html"
    paginate_by = 12

    def get_queryset(self):
        queryset = (
            Product.objects.select_related("vendor")
            .prefetch_related(
                Prefetch(
                    "category",
                    queryset=Category.objects.only("id", "name", "slug"),
                )
            )
            .order_by("-created_at")
        )
        category_slug = self.request.GET.get("category")
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.order_by("name")
        context["active_category"] = self.request.GET.get("category", "")
        context["cart_form"] = CartAddForm()
        return context


class ProductDetailView(DetailView):
    model = Product
    context_object_name = "product"
    template_name = "core/product_detail.html"

    def get_queryset(self):
        return Product.objects.select_related("vendor").prefetch_related(
            Prefetch(
                "category",
                queryset=Category.objects.only("id", "name", "slug"),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cart_form"] = CartAddForm()
        return context


def cart_detail(request):
    items, total = cart_contents(request)
    return render(
        request,
        "core/cart.html",
        {
            "items": items,
            "total": total,
            "exceeds_stock": any(item["exceeds_stock"] for item in items),
        },
    )


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = CartAddForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a quantity of at least 1.")
        return redirect("product_detail", pk=product.pk)

    quantity = form.cleaned_data["quantity"]
    if product.stock < 1:
        messages.error(request, f"{product.name} is out of stock.")
        return redirect("product_detail", pk=product.pk)

    cart = _raw_cart(request)
    current = 0
    existing = cart.get(str(product.pk), 0)
    try:
        current = int(existing)
    except (TypeError, ValueError):
        current = 0
    new_quantity = current + quantity
    if new_quantity > product.stock:
        messages.error(
            request,
            f"Only {product.stock} of {product.name} available.",
        )
        return redirect("product_detail", pk=product.pk)

    cart[str(product.pk)] = new_quantity
    _save_cart(request, cart)
    messages.success(request, f"Added {quantity} × {product.name} to your cart.")
    return redirect("cart_detail")


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = CartUpdateForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid quantity.")
        return redirect("cart_detail")

    quantity = form.cleaned_data["quantity"]
    cart = _raw_cart(request)
    key = str(product.pk)
    if quantity == 0:
        cart.pop(key, None)
        messages.success(request, f"Removed {product.name} from your cart.")
    elif quantity > product.stock:
        messages.error(
            request,
            f"Only {product.stock} of {product.name} available.",
        )
        return redirect("cart_detail")
    else:
        cart[key] = quantity
        messages.success(request, f"Updated {product.name} to {quantity}.")

    _save_cart(request, cart)
    return redirect("cart_detail")


@require_POST
def cart_remove(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    cart = _raw_cart(request)
    if cart.pop(str(product.pk), None) is not None:
        messages.success(request, f"Removed {product.name} from your cart.")
    _save_cart(request, cart)
    return redirect("cart_detail")


@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):
    items, total = cart_contents(request)
    exceeds_stock = any(item["exceeds_stock"] for item in items)
    if request.method == "POST":
        if not items:
            messages.error(request, "Your cart is empty.")
            return redirect("cart_detail")
        if exceeds_stock:
            messages.error(
                request,
                "Update your cart so every quantity is in stock.",
            )
            return redirect("cart_detail")
        try:
            order = place_order(request.user, _raw_cart(request))
        except CartError as exc:
            messages.error(request, str(exc))
            return redirect("cart_detail")
        _save_cart(request, {})
        messages.success(request, "Your order has been placed.")
        return redirect("order_confirmation", pk=order.pk)

    return render(
        request,
        "core/checkout.html",
        {
            "items": items,
            "total": total,
            "exceeds_stock": exceeds_stock,
        },
    )


@login_required
def order_confirmation(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related(
            Prefetch(
                "items",
                queryset=OrderItem.objects.select_related(
                    "product",
                    "product__vendor",
                ).prefetch_related("product__category"),
            )
        ),
        pk=pk,
        customer=request.user,
    )
    return render(request, "core/order_confirmation.html", {"order": order})
