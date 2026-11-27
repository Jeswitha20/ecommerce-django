from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from core.models import Category, Product

User = get_user_model()

CATEGORY_NAMES = ("Electronics", "Clothing", "Books", "Home Decor")

PRODUCTS = (
    (
        "Electronics",
        "Wireless Noise-Cancelling Headphones",
        "Over-ear headphones with active noise cancellation, a 30-hour battery, and a fold-flat case for commuting.",
        Decimal("129.99"),
        36,
    ),
    (
        "Electronics",
        "65W USB-C Laptop Charger",
        "Compact gallium-nitride charger with a detachable USB-C cable. Charges a laptop and a phone from one brick.",
        Decimal("34.50"),
        80,
    ),
    (
        "Electronics",
        "Portable Bluetooth Speaker",
        "Pocket speaker with a fabric grille, 12-hour playback, and an IPX7 rating for the kitchen or the beach.",
        Decimal("59.00"),
        24,
    ),
    (
        "Clothing",
        "Organic Cotton Crewneck T-Shirt",
        "Midweight organic cotton tee with a ribbed collar and a straight hem. Pre-washed so it holds its shape.",
        Decimal("28.00"),
        120,
    ),
    (
        "Clothing",
        "Merino Wool Beanie",
        "Fine-gauge merino beanie that stays warm without itching. Folds flat into a coat pocket.",
        Decimal("22.50"),
        64,
    ),
    (
        "Clothing",
        "Slim-Fit Stretch Chinos",
        "Cotton-elastane chinos with a tapered leg, coin pocket, and a hidden interior waistband button.",
        Decimal("68.00"),
        40,
    ),
    (
        "Books",
        "The Design of Everyday Things",
        "Don Norman's guide to how everyday objects signal how they should be used, revised for digital products.",
        Decimal("18.95"),
        55,
    ),
    (
        "Books",
        "Kitchen Confidential",
        "Anthony Bourdain's account of restaurant kitchens, from the prep line to the late service.",
        Decimal("16.00"),
        30,
    ),
    (
        "Books",
        "A Field Guide to Urban Birds",
        "Illustrated guide to the species most often seen from apartment windows, parks, and rooftops.",
        Decimal("24.50"),
        18,
    ),
    (
        "Home Decor",
        "Linen Throw Pillow Cover",
        "Stonewashed European linen cover with a hidden zipper. Fits a standard 18-inch insert.",
        Decimal("32.00"),
        70,
    ),
    (
        "Home Decor",
        "Ceramic Pour-Over Coffee Set",
        "Speckled stoneware dripper and matching mug, sized for a single 300 ml cup.",
        Decimal("48.00"),
        22,
    ),
    (
        "Home Decor",
        "Brass Adjustable Desk Lamp",
        "Unlacquered brass lamp with a weighted base and a fabric-lined shade. Takes a standard E26 bulb.",
        Decimal("89.00"),
        15,
    ),
)


class Command(BaseCommand):
    help = "Create a vendor, four store categories, and twelve sample products."

    def handle(self, *args, **options):
        vendor = User.objects.filter(is_vendor=True).order_by("pk").first()
        if vendor is None:
            vendor = User.objects.create_user(
                username="vendor",
                email="vendor@example.com",
                password="vendor-pass-123",
                is_vendor=True,
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Created vendor '{vendor.username}' (password: vendor-pass-123)."
                )
            )
        else:
            self.stdout.write(f"Using existing vendor '{vendor.username}'.")

        categories = {}
        for name in CATEGORY_NAMES:
            category, created = Category.objects.get_or_create(name=name)
            categories[name] = category
            if created:
                self.stdout.write(f"Created category '{category.name}'.")
            else:
                self.stdout.write(f"Category '{category.name}' already exists.")

        created_products = 0
        for category_name, name, description, price, stock in PRODUCTS:
            _product, created = Product.objects.get_or_create(
                name=name,
                defaults={
                    "category": categories[category_name],
                    "vendor": vendor,
                    "description": description,
                    "price": price,
                    "stock": stock,
                },
            )
            if created:
                created_products += 1
                self.stdout.write(f"Created product '{name}'.")
            else:
                self.stdout.write(f"Product '{name}' already exists.")

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete. Vendor '{vendor.username}', "
                f"{len(categories)} categories, "
                f"{created_products} new products."
            )
        )
