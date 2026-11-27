from django.contrib import admin

from .models import Category, Order, OrderItem, Product


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ("product",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "vendor", "category", "price", "stock", "created_at")
    list_filter = ("category", "vendor__is_vendor")
    search_fields = ("name", "description", "vendor__username")
    raw_id_fields = ("vendor",)
    list_select_related = ("vendor", "category")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("pk", "customer", "status", "total_price", "created_at")
    list_filter = ("status",)
    search_fields = ("customer__username", "customer__email")
    raw_id_fields = ("customer",)
    inlines = (OrderItemInline,)
    list_select_related = ("customer",)
