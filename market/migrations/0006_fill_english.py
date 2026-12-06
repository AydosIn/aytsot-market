"""Fill the new English fields for sample data seeded before English existed."""
from django.db import migrations

from market.seed_en import CATEGORY_EN, TITLE_EN, demo_description, shop_description


def fill(apps, schema_editor):
    Category = apps.get_model("market", "Category")
    Product = apps.get_model("market", "Product")
    for c in Category.objects.filter(name_en=""):
        if c.slug in CATEGORY_EN:
            c.name_en = CATEGORY_EN[c.slug]
            c.save(update_fields=["name_en"])
    for p in Product.objects.filter(title_en="", title_uz__in=list(TITLE_EN)).select_related("seller"):
        p.title_en = TITLE_EN[p.title_uz]
        for uz, en in (shop_description(p.title_uz, p.seller.shop_name), demo_description(p.title_uz)):
            if p.description_uz == uz and not p.description_en:
                p.description_en = en
        p.save(update_fields=["title_en", "description_en"])


class Migration(migrations.Migration):
    dependencies = [("market", "0005_category_name_en_product_description_en_and_more")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
