from django.contrib import admin

from .models import Category, Order, Product, Review, Seller


@admin.register(Seller)
class SellerAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "name", "phone", "api_token", "telegram_chat_id")
    search_fields = ("shop_name", "name", "phone")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name_uz", "slug", "fee_percent", "position")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title_uz", "seller", "category", "price", "stock", "status", "source", "created_at")
    list_filter = ("status", "category", "source")
    search_fields = ("title_uz", "title_ru")
    list_editable = ("price", "stock", "status")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "seller", "quantity", "total", "fee", "status", "created_at")
    list_filter = ("status", "seller")
    list_editable = ("status",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "rating", "author", "created_at")
