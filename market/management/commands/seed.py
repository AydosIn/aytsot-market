"""Wipe the marketplace and fill it with believable sample data.

    python manage.py seed

Creates categories, ~10 sample shops with ~90 products, 60 days of orders and
reviews, and the demo seller "Malika tikuvchilik" whose API token is
settings.DEMO_TOKEN (default: demo-<market>-token).
"""
import random
import zlib
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from market.seed_en import CATEGORY_EN, TITLE_EN, demo_description, shop_description
from market.models import Category, Order, Product, Review, Seller, StoredFile

IMAGES = Path(settings.BASE_DIR) / "seed_images"  # seed_images/<key>/*.jpg

CATEGORIES = [
    # slug, uz, ru, icon, tint, fee %, attributes
    ("ayollar-kiyimi", "Ayollar kiyimi", "Женская одежда", "👗", "#fce7f3", 15, ["material", "size", "color"]),
    ("erkaklar-kiyimi", "Erkaklar kiyimi", "Мужская одежда", "👔", "#e0f2fe", 15, ["material", "size", "color"]),
    ("bolalar", "Bolalar uchun", "Детские товары", "🧸", "#fef3c7", 13, ["age", "material", "size"]),
    ("uy-tekstili", "Uy tekstili", "Домашний текстиль", "🛏", "#ede9fe", 12, ["material", "size", "color"]),
    ("kulolchilik", "Kulolchilik va idishlar", "Керамика и посуда", "🏺", "#ffedd5", 12, ["material", "volume", "color"]),
    ("hunarmandchilik", "Hunarmandchilik", "Ремёсла", "🧵", "#ecfccb", 12, ["material", "size", "technique"]),
    ("oziq-ovqat", "Uy oziq-ovqati", "Домашние продукты", "🍯", "#fef9c3", 10, ["weight", "ingredients", "shelf_life"]),
    ("kosmetika", "Tabiiy kosmetika", "Натуральная косметика", "🧴", "#dcfce7", 14, ["volume", "ingredients", "skin_type"]),
]

COLORS = [("Ko'k", "синий", "ko'k"), ("Qizil", "красный", "qizil"), ("Yashil", "зелёный", "yashil"),
          ("Oq", "белый", "oq"), ("Qora", "чёрный", "qora"), ("Bej", "бежевый", "bej"), ("Bordo", "бордовый", "bordo")]

# category -> list of (image key, title_uz, title_ru, price_lo, price_hi in thousands, attributes)
TEMPLATES = {
    "ayollar-kiyimi": [
        ("dress-long", "Paxta ko'ylak, uzun yengli", "Хлопковое платье с длинным рукавом", 150, 220, {"material": "100% paxta", "size": "42–50"}),
        ("dress-summer", "Yozgi paxta ko'ylak, gulli", "Летнее хлопковое платье в цветочек", 140, 210, {"material": "paxta", "size": "44–52"}),
        ("dress-atlas", "Atlas ko'ylak, milliy naqshli", "Платье из атласа с национальным узором", 230, 390, {"material": "atlas", "size": "42–48"}),
        ("dress-adras", "Adras ko'ylak", "Платье из адраса", 260, 420, {"material": "adras", "size": "44–50"}),
        ("dress-knit", "Trikotaj ko'ylak", "Трикотажное платье", 110, 170, {"material": "trikotaj", "size": "46–56"}),
        ("suit-women", "Ayollar kostyumi, ikki qismli", "Женский костюм-двойка", 280, 460, {"material": "kostyumbop mato", "size": "42–50"}),
        ("scarf-cotton", "Paxta ro'mol", "Хлопковый платок", 45, 95, {"material": "paxta", "size": "90×90 sm"}),
    ],
    "erkaklar-kiyimi": [
        ("shirt-men", "Erkaklar ko'ylagi, paxta", "Мужская рубашка, хлопок", 120, 210, {"material": "paxta", "size": "M–XXL"}),
        ("chapan", "Chopon, an'anaviy", "Традиционный чапан", 450, 900, {"material": "atlas, paxta", "size": "48–56"}),
    ],
    "bolalar": [
        ("girl-dress", "Qizlar ko'ylagi, paxta", "Платье для девочки, хлопок", 85, 150, {"age": "3–8 yosh", "material": "paxta"}),
        ("pajama", "Bolalar pijamasi", "Детская пижама", 70, 120, {"age": "2–10 yosh", "material": "trikotaj"}),
        ("kid-sweater", "To'qilgan bolalar kofta", "Вязаная детская кофта", 110, 190, {"age": "1–6 yosh", "material": "jun"}),
        ("wood-toys", "Yog'och o'yinchoq to'plami", "Набор деревянных игрушек", 90, 180, {"age": "1–4 yosh", "material": "yog'och"}),
    ],
    "uy-tekstili": [
        ("bedding", "Paxta choyshab to'plami, 2 kishilik", "Комплект постельного белья из хлопка, 2-спальный", 220, 380, {"material": "100% paxta", "size": "2 kishilik"}),
        ("kurpacha", "Ko'rpacha, qo'lda tikilgan", "Курпача ручной работы", 250, 450, {"material": "paxta, atlas", "size": "200×70 sm"}),
        ("tablecloth", "Dasturxon, milliy naqshli", "Скатерть с национальным узором", 120, 260, {"material": "zig'ir", "size": "150×220 sm"}),
        ("towels", "Sochiq to'plami", "Набор полотенец", 90, 170, {"material": "paxta mahra", "size": "3 dona"}),
    ],
    "kulolchilik": [
        ("piala", "Rishton piyolasi, 6 dona", "Риштанские пиалы, 6 шт.", 120, 240, {"material": "sopol", "volume": "250 ml"}),
        ("lagan", "Rishton lagani, katta", "Риштанский ляган, большой", 180, 420, {"material": "sopol", "volume": "Ø 38 sm"}),
        ("teapot", "Choynak, qo'lda bo'yalgan", "Заварочный чайник ручной росписи", 110, 220, {"material": "sopol", "volume": "1 l"}),
        ("bowls", "Sopol kosa to'plami", "Набор керамических кос", 140, 260, {"material": "sopol", "volume": "500 ml"}),
    ],
    "hunarmandchilik": [
        ("suzani", "Suzani, qo'lda tikilgan", "Сюзане ручной вышивки", 600, 1800, {"material": "paxta, ipak ip", "technique": "qo'l kashtasi"}),
        ("pillow", "Kashtali yostiq jildi", "Вышитая наволочка для подушки", 80, 160, {"material": "paxta", "size": "45×45 sm"}),
        ("wallet", "Charm hamyon, qo'lda", "Кожаный кошелёк ручной работы", 120, 260, {"material": "tabiiy charm"}),
        ("silk-scarf", "Ipak sharf, Marg'ilon", "Шёлковый шарф, Маргилан", 180, 350, {"material": "tabiiy ipak", "size": "180×50 sm"}),
    ],
    "oziq-ovqat": [
        ("honey", "Tog' asali", "Горный мёд", 90, 160, {"weight": "1 kg", "shelf_life": "12 oy"}),
        ("apricot", "O'rik qoqi", "Курага", 45, 85, {"weight": "500 g", "shelf_life": "6 oy"}),
        ("jam", "Uy murabbosi, anjir", "Домашнее варенье из инжира", 40, 75, {"weight": "720 g", "shelf_life": "12 oy"}),
        ("navat", "Navvot, tabiiy", "Нават натуральный", 35, 70, {"weight": "600 g", "shelf_life": "12 oy"}),
    ],
    "kosmetika": [
        ("soap", "Tabiiy sovun, qo'lda", "Натуральное мыло ручной работы", 25, 55, {"volume": "120 g", "skin_type": "barcha teri"}),
        ("oil", "Usma moyi", "Масло усьмы", 35, 70, {"volume": "50 ml"}),
        ("rosewater", "Atirgul suvi", "Розовая вода", 30, 65, {"volume": "200 ml", "skin_type": "quruq teri"}),
    ],
}

SHOPS = [
    ("Nilufar", "Nilufar atelye", ["ayollar-kiyimi", "bolalar"]),
    ("Zarina", "Zarina moda", ["ayollar-kiyimi", "erkaklar-kiyimi"]),
    ("Dilnoza", "Dilnoza tikuv uyi", ["ayollar-kiyimi", "uy-tekstili"]),
    ("Sardor", "Marg'ilon atlas", ["ayollar-kiyimi", "hunarmandchilik"]),
    ("Mohira", "Mohira style", ["ayollar-kiyimi"]),
    ("Bobur", "Rishton kulol", ["kulolchilik"]),
    ("Gulnora", "Buxoro suzani", ["hunarmandchilik", "uy-tekstili"]),
    ("Kamola", "Bolajon kiyimlari", ["bolalar"]),
    ("Shahlo", "Navro'z tekstil", ["uy-tekstili", "erkaklar-kiyimi"]),
    ("Otabek", "Tog' ne'matlari", ["oziq-ovqat"]),
    ("Madina", "Tabiat sovun", ["kosmetika", "oziq-ovqat"]),
]

DEMO_PRODUCTS = [
    # image key, title_uz, title_ru, category, price, old price, attrs, weight (how often it sells)
    ("demo-hero", "Qizil paxta ko'ylak, kalta yengli", "Красное хлопковое платье с коротким рукавом", "ayollar-kiyimi", 185000, 215000,
     {"material": "100% paxta", "size": "44–50", "color": "qizil"}, 6),
    ("dress-atlas", "Atlas ko'ylak, milliy naqshli", "Платье из атласа с национальным узором", "ayollar-kiyimi", 290000, None,
     {"material": "atlas", "size": "42–48", "color": "rang-barang"}, 2),
    ("dress-summer", "Yozgi paxta ko'ylak, gulli", "Летнее хлопковое платье в цветочек", "ayollar-kiyimi", 165000, None,
     {"material": "paxta", "size": "44–52"}, 3),
    ("dress-knit", "Trikotaj ko'ylak", "Трикотажное платье", "ayollar-kiyimi", 135000, 150000,
     {"material": "trikotaj", "size": "46–56"}, 2),
    ("girl-dress", "Qizlar ko'ylagi, paxta", "Платье для девочки, хлопок", "bolalar", 120000, None,
     {"age": "3–8 yosh", "material": "paxta"}, 2),
    ("bedding", "Paxta choyshab to'plami, 2 kishilik", "Комплект постельного белья из хлопка, 2-спальный", "uy-tekstili", 310000, None,
     {"material": "100% paxta", "size": "2 kishilik"}, 1),
]

REVIEWS = [
    (5, "Juda chiroyli, sifati zo'r!"), (5, "O'lchami to'g'ri keldi, rahmat."), (5, "Mato yumshoq, tavsiya qilaman."),
    (5, "Tez yetkazib berishdi, rangi rasmdagidek."), (4, "Yaxshi, lekin biroz kattaroq ekan."),
    (5, "Onamga sovg'a qildim, juda yoqdi."), (4, "Narxiga arziydi."), (5, "Ikkinchi marta buyurtma qildim."),
    (3, "Yetkazish biroz kechikdi."), (5, "Tikilishi puxta, ip chiqmagan."),
]
AUTHORS = ["Aziza", "Feruza", "Jasur", "Malohat", "Nodira", "Umida", "Shoxrux", "Lola", "Barno", "Sevara"]


class Command(BaseCommand):
    help = "Wipe all data and load demo sample data"

    def handle(self, *args, **opts):
        rng = random.Random(zlib.crc32(settings.MARKET_SLUG.encode()))
        now = timezone.now()

        Review.objects.all().delete()
        Order.objects.all().delete()
        Product.objects.all().delete()
        Seller.objects.all().delete()
        Category.objects.all().delete()
        StoredFile.objects.filter(name__startswith="products/").delete()

        photo_pools, used = {}, {}
        for d in sorted(IMAGES.glob("*/")):
            photo_pools[d.name] = sorted(d.glob("*.jpg"))
        if not photo_pools:
            self.stdout.write(self.style.WARNING(f"No photos in {IMAGES}: products will have no images."))

        def attach_photo(p, key):
            pool = photo_pools.get(key) or []
            if not pool:
                return
            i = used.get(key, 0)
            used[key] = i + 1
            f = pool[i % len(pool)]
            p.photo.save(f"{key}-{i}.jpg", ContentFile(f.read_bytes()), save=False)

        cats = {}
        for i, (slug, uz, ru, icon, tint, fee, attrs) in enumerate(CATEGORIES):
            cats[slug] = Category.objects.create(slug=slug, name_uz=uz, name_ru=ru, name_en=CATEGORY_EN[slug],
                                                 icon=icon, tint=tint,
                                                 fee_percent=fee, attributes=attrs, position=i)

        orders, reviews = [], []

        def add_history(p, sales_per_week, days=60, demo=False):
            for d in range(days):
                n = sum(1 for _ in range(4) if rng.random() < sales_per_week / 28)
                for _ in range(n):
                    when = now - timedelta(days=d, hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
                    if when < p.created_at:
                        continue
                    qty = 1 if rng.random() < 0.85 else 2
                    total = p.price * qty
                    status = Order.DELIVERED if d > 2 else Order.NEW
                    if rng.random() < (0.07 if demo else 0.04):
                        status = Order.RETURNED
                    orders.append(Order(product=p, seller=p.seller, quantity=qty, unit_price=p.price, total=total,
                                        fee=round(total * p.category.fee_percent / 100), status=status,
                                        buyer_name=rng.choice(AUTHORS), created_at=when))
                    if rng.random() < 0.3:
                        rating, text = rng.choice([r for r in REVIEWS if r[0] >= 4] if demo else REVIEWS)
                        reviews.append(Review(product=p, rating=rating, text=text, author=rng.choice(AUTHORS),
                                              created_at=min(now, when + timedelta(days=rng.randint(1, 4)))))

        # Sample shops
        for name, shop, shop_cats in SHOPS:
            s = Seller.objects.create(name=name, shop_name=shop, phone=f"+998 9{rng.randint(0,9)} {rng.randint(100,999)} {rng.randint(10,99)} {rng.randint(10,99)}")
            for slug in shop_cats:
                pool = TEMPLATES[slug]
                if slug == "ayollar-kiyimi":  # hero category: every shop has cotton dresses
                    picks = pool[:2] + rng.sample(pool[2:], k=rng.randint(2, 3))
                else:
                    picks = rng.sample(pool, k=min(len(pool), rng.randint(3, 5)))
                for (key, title_uz, title_ru, lo, hi, attrs) in picks:
                    price = rng.randint(lo, hi) // 5 * 5 * 1000
                    old = price * 100 // rng.choice([75, 80, 85, 90]) // 1000 * 1000 if rng.random() < 0.35 else None
                    p = Product(
                        seller=s, category=cats[slug], title_uz=title_uz, title_ru=title_ru,
                        title_en=TITLE_EN[title_uz],
                        description_uz=shop_description(title_uz, shop)[0],
                        description_ru=f"{title_ru}. Магазин «{shop}». Доставка по всему Узбекистану.",
                        description_en=shop_description(title_uz, shop)[1],
                        attributes=dict(attrs), price=price, old_price=old, stock=rng.randint(3, 40),
                        created_at=now - timedelta(days=rng.randint(20, 90), hours=rng.randint(0, 23)),
                    )
                    attach_photo(p, key)
                    p.save()
                    add_history(p, sales_per_week=rng.uniform(0.3, 4))

        # The demo seller (the one the bot connects as)
        demo = Seller.objects.create(name="Malika", shop_name="Malika tikuvchilik", phone="+998 90 123 45 67",
                                     api_token=settings.DEMO_TOKEN)
        weights = []
        for key, title_uz, title_ru, slug, price, old, attrs, w in DEMO_PRODUCTS:
            p = Product(
                seller=demo, category=cats[slug], title_uz=title_uz, title_ru=title_ru,
                title_en=TITLE_EN[title_uz],
                description_uz=demo_description(title_uz)[0],
                description_ru=f"{title_ru}. Пошито дома из качественной ткани. Есть все размеры.",
                description_en=demo_description(title_uz)[1],
                attributes=attrs, price=price, old_price=old, stock=rng.randint(4, 15),
                created_at=now - timedelta(days=rng.randint(35, 60)),
            )
            attach_photo(p, key)
            p.save()
            weights.append((p, w))
        total_w = sum(w for _, w in weights)
        for p, w in weights:
            add_history(p, sales_per_week=14 * w / total_w, demo=True)

        Order.objects.bulk_create(orders)
        Review.objects.bulk_create(reviews)

        self.stdout.write(self.style.SUCCESS(
            f"{settings.MARKET_NAME}: {Seller.objects.count()} sellers, {Product.objects.count()} products, "
            f"{len(orders)} orders, {len(reviews)} reviews.\nDemo seller API token: {settings.DEMO_TOKEN}"
        ))
