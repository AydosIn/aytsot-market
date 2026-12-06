import math
import secrets

from django.db import models
from django.db.models import Avg, Sum
from django.utils import timezone

from .i18n import get_lang


def new_token():
    return secrets.token_urlsafe(24)


class Seller(models.Model):
    name = models.CharField(max_length=120)
    shop_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    api_token = models.CharField(max_length=64, unique=True, default=new_token)
    telegram_chat_id = models.CharField(max_length=40, blank=True)
    webhook_url = models.URLField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.shop_name


class Category(models.Model):
    slug = models.SlugField(unique=True)
    name_uz = models.CharField(max_length=80)
    name_ru = models.CharField(max_length=80)
    name_en = models.CharField(max_length=80, blank=True)
    icon = models.CharField(max_length=8, default="🛍")
    tint = models.CharField(max_length=9, default="#f1f5f9")
    fee_percent = models.PositiveSmallIntegerField(default=12)
    # Attribute names a listing in this category should fill in.
    attributes = models.JSONField(default=list, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name_uz

    @property
    def name(self):
        """Name in the visitor's language (falls back to Uzbek)."""
        lang = get_lang()
        return (self.name_ru if lang == "ru" else self.name_en if lang == "en" else "") or self.name_uz


class Product(models.Model):
    DRAFT, ACTIVE, REMOVED = "draft", "active", "removed"
    STATUSES = [(DRAFT, "Draft"), (ACTIVE, "Active"), (REMOVED, "Removed")]

    seller = models.ForeignKey(Seller, on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    title_uz = models.CharField(max_length=200)
    title_ru = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    description_uz = models.TextField(blank=True)
    description_ru = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    attributes = models.JSONField(default=dict, blank=True)
    price = models.PositiveIntegerField(help_text="In soums")
    old_price = models.PositiveIntegerField(null=True, blank=True, help_text="Crossed-out price before discount")
    stock = models.PositiveIntegerField(default=1)
    photo = models.FileField(upload_to="products/", blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=ACTIVE)
    source = models.CharField(max_length=20, default="manual")  # "api" when the bot created it
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title_uz

    @property
    def sold_count(self):
        return self.orders.exclude(status=Order.RETURNED).aggregate(s=Sum("quantity"))["s"] or 0

    @property
    def title(self):
        """Title in the visitor's language (falls back to Uzbek)."""
        lang = get_lang()
        return (self.title_ru if lang == "ru" else self.title_en if lang == "en" else "") or self.title_uz

    @property
    def description(self):
        lang = get_lang()
        return (self.description_ru if lang == "ru" else self.description_en if lang == "en" else "") or self.description_uz

    @property
    def discount(self):
        if self.old_price and self.old_price > self.price:
            return round(100 * (self.old_price - self.price) / self.old_price)
        return 0

    @property
    def monthly(self):
        """Installment price shown on cards: 12 months, rounded up to 100."""
        return math.ceil(self.price / 12 / 100) * 100

    @property
    def rating(self):
        r = self.reviews.aggregate(a=Avg("rating"))["a"]
        return round(r, 1) if r else None


class Buyer(models.Model):
    """A shopper, logged in by phone number (demo: the code is shown on screen)."""
    phone = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name or self.phone


class Order(models.Model):
    NEW, DELIVERED, RETURNED = "new", "delivered", "returned"
    STATUSES = [(NEW, "New"), (DELIVERED, "Delivered"), (RETURNED, "Returned")]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="orders")
    seller = models.ForeignKey(Seller, on_delete=models.CASCADE, related_name="orders")
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    fee = models.PositiveIntegerField(help_text="Marketplace commission, soums")
    status = models.CharField(max_length=10, choices=STATUSES, default=NEW)
    buyer_name = models.CharField(max_length=80, blank=True)
    buyer = models.ForeignKey(Buyer, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    checkout = models.CharField(max_length=12, blank=True, db_index=True, help_text="Groups the items of one checkout")
    pickup_point = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def place(cls, product, quantity=1, buyer_name="", when=None, status=None, buyer=None, checkout="", pickup_point=""):
        total = product.price * quantity
        return cls.objects.create(
            product=product,
            seller=product.seller,
            quantity=quantity,
            unit_price=product.price,
            total=total,
            fee=round(total * product.category.fee_percent / 100),
            status=status or cls.NEW,
            buyer_name=buyer_name,
            buyer=buyer,
            checkout=checkout,
            pickup_point=pickup_point,
            created_at=when or timezone.now(),
        )


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=300, blank=True)
    author = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class StoredFile(models.Model):
    """Uploaded files kept in the database, so photos survive on serverless hosts (Vercel)."""
    name = models.CharField(max_length=255, unique=True)
    content = models.BinaryField()
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
