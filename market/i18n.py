"""Three interface languages: Uzbek (default), Russian, English.

Each visitor picks a language with the switcher in the top bar; it is kept in
their session, so different users can use different languages at once.

Usage: t("Savat") in Python, {% t "Savat" %} in templates. Keys are the Uzbek
text; {name} placeholders are filled from keyword arguments.
"""
import re
from contextvars import ContextVar

from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

LANGS = [("uz", "O'zbekcha"), ("ru", "Русский"), ("en", "English")]
CODES = {code for code, _ in LANGS}
_lang = ContextVar("lang", default="uz")


def get_lang():
    return _lang.get()


# Uzbek key -> (Russian, English), or (Uzbek, Russian, English) when the key is
# only an id (e.g. "order:new", because "Yangi" also means "new arrival").
# Counted phrases give plural forms: Russian (1, 2-4, 5+), English (1, other).
STRINGS = {
    # header, top bar, footer
    "onlayn do'kon": ("онлайн-магазин", "online store"),
    "Shahar:": ("Город:", "City:"),
    "Toshkent": ("Ташкент", "Tashkent"),
    "Topshirish punktlari": ("Пункты выдачи", "Pickup points"),
    "Sotuvchi bo'lish": ("Стать продавцом", "Become a seller"),
    "Savol-javob": ("Вопрос-ответ", "FAQ"),
    "Buyurtmalarim": ("Мои заказы", "My orders"),
    "Katalog": ("Каталог", "Catalog"),
    "Kirish": ("Войти", "Sign in"),
    "Profil": ("Профиль", "Profile"),
    "Saralangan": ("Избранное", "Favorites"),
    "Savat": ("Корзина", "Cart"),
    "Chegirmalar": ("Скидки", "Deals"),
    "Biz haqimizda": ("О нас", "About us"),
    "Vakansiyalar": ("Вакансии", "Careers"),
    "Foydalanuvchilarga": ("Покупателям", "For customers"),
    "Biz bilan bog'lanish": ("Связаться с нами", "Contact us"),
    "Tadbirkorlarga": ("Предпринимателям", "For businesses"),
    "Sotuvchi kabinetiga kirish": ("Вход в кабинет продавца", "Seller cabinet sign-in"),
    "Ilovani yuklab olish": ("Скачать приложение", "Get the app"),
    "Mahsulotlar va turkumlar izlash": ("Искать товары и категории", "Search products and categories"),
    "Qidirish": ("Искать", "Search"),
    "footer:legal": (
        "{market} — Ayt-Sot hakaton taqdimoti uchun yaratilgan demo marketpleys, hech qanday haqiqiy marketpleysga "
        "aloqasi yo'q. Do'konlar va mahsulotlar namunaviy ma'lumotlar. Namuna rasmlar: Openverse (Creative Commons), "
        "/credits/ sahifasiga qarang.",
        "{market} — демо-маркетплейс для питча Ayt-Sot на хакатоне, не связан ни с одним реальным маркетплейсом. "
        "Магазины и товары — тестовые данные. Фото: Openverse (Creative Commons), см. /credits/.",
        "{market} is a demo marketplace built for the Ayt-Sot hackathon pitch and is not affiliated with any real "
        "marketplace. Shops and products are sample data. Sample photos: Openverse (Creative Commons), see /credits/.",
    ),
    # money
    "so'm": ("сум", "soum"),
    "so'm/oyiga": ("сум/мес", "soum/mo"),
    # product cards
    "Yangi": ("Новинка", "New"),
    "{n} sharh": (("{n} отзыв", "{n} отзыва", "{n} отзывов"), ("{n} review", "{n} reviews")),
    "Saralanganga": ("В избранное", "Add to favorites"),
    "Savatga qo'shish": ("В корзину", "Add to cart"),
    # home and lists
    "Ovoz bilan ayting, biz sotuvga chiqaramiz": ("Скажите голосом, а мы выставим на продажу", "Say it out loud, we'll put it on sale"),
    "Mahsulot rasmini va ovozli xabarni Telegramga yuboring: 30 soniyada {market}da tayyor e'lon.": (
        "Отправьте фото товара и голосовое сообщение в Telegram: через 30 секунд объявление готово на {market}.",
        "Send a product photo and a voice message in Telegram: a ready listing on {market} in 30 seconds."),
    "jonli": ("в реальном времени", "live"),
    "Yangi mahsulotlar": ("Новинки", "New arrivals"),
    "Ommabop": ("Популярное", "Popular"),
    "«{q}» so'rovi bo'yicha": ("По запросу «{q}»", "Results for “{q}”"),
    "Yangilari": ("Сначала новые", "Newest"),
    "Arzonroq": ("Дешевле", "Cheapest"),
    "Qimmatroq": ("Дороже", "Most expensive"),
    "{n} ta mahsulot topildi": (("Найден {n} товар", "Найдено {n} товара", "Найдено {n} товаров"), ("{n} product found", "{n} products found")),
    "Hech narsa topilmadi.": ("Ничего не найдено.", "Nothing found."),
    "Bosh sahifa": ("Главная", "Home"),
    "Yangi mahsulot sotuvga chiqdi": ("Новый товар в продаже", "A new product is on sale"),
    "Yoqqan mahsulotlarni yurakcha bilan belgilang, ular shu yerda turadi.": (
        "Отмечайте понравившиеся товары сердечком, они появятся здесь.", "Tap the heart on products you like and they'll show up here."),
    # product page
    "{n} ta buyurtma": (("{n} заказ", "{n} заказа", "{n} заказов"), ("{n} order", "{n} orders")),
    "Sotuvchi:": ("Продавец:", "Seller:"),
    "Yetkazib berish:": ("Доставка:", "Delivery:"),
    "1 kun, bepul": ("1 день, бесплатно", "1 day, free"),
    "Miqdori:": ("Количество:", "Quantity:"),
    "Sotuvda {n} dona bor": ("В наличии {n} шт.", "{n} in stock"),
    "Sotuvda qolmadi": ("Нет в наличии", "Out of stock"),
    "Narx:": ("Цена:", "Price:"),
    "12 oyga muddatli to'lov": ("рассрочка на 12 месяцев", "12-month installments"),
    "Tugmani 1 bosishda xarid": ("Купить в 1 клик", "Buy in 1 click"),
    "{n} kishi sotib oldi": (("Купил {n} человек", "Купили {n} человека", "Купили {n} человек"), ("{n} person bought this", "{n} people bought this")),
    "Mahsulot tavsifi": ("Описание товара", "Product description"),
    "Xususiyatlar": ("Характеристики", "Specifications"),
    "Sharhlar": ("Отзывы", "Reviews"),
    "{n} ta baho": (("{n} оценка", "{n} оценки", "{n} оценок"), ("{n} rating", "{n} ratings")),
    "Hali sharhlar yo'q.": ("Пока нет отзывов.", "No reviews yet."),
    "O'xshash mahsulotlar": ("Похожие товары", "Similar products"),
    "Xaridor": ("Покупатель", "Buyer"),
    # attribute names
    "Material": ("Материал", "Material"),
    "O'lcham": ("Размер", "Size"),
    "Rang": ("Цвет", "Color"),
    "Yosh": ("Возраст", "Age"),
    "Hajm": ("Объём", "Volume"),
    "Og'irlik": ("Вес", "Weight"),
    "Tarkibi": ("Состав", "Ingredients"),
    "Saqlash muddati": ("Срок хранения", "Shelf life"),
    "Teri turi": ("Тип кожи", "Skin type"),
    "Texnika": ("Техника", "Technique"),
    # cart
    "Savatingiz": ("Ваша корзина", "Your cart"),
    "{n} ta mahsulot": (("{n} товар", "{n} товара", "{n} товаров"), ("{n} item", "{n} items")),
    "Sotuvchi: {shop}": ("Продавец: {shop}", "Seller: {shop}"),
    "Faqat {n} dona qoldi": ("Осталось всего {n} шт.", "Only {n} left"),
    "Sotuvda bor": ("В наличии", "In stock"),
    "O'chirish": ("Удалить", "Remove"),
    "Buyurtmangiz": ("Ваш заказ", "Your order"),
    "Mahsulotlar ({n})": ("Товары ({n})", "Items ({n})"),
    "Chegirma": ("Скидка", "Discount"),
    "Yetkazib berish": ("Доставка", "Delivery"),
    "Bepul": ("Бесплатно", "Free"),
    "Jami": ("Итого", "Total"),
    "Rasmiylashtirishga o'tish": ("Перейти к оформлению", "Proceed to checkout"),
    "Keyingi qadamda telefon raqam bilan kirasiz": ("На следующем шаге вы войдёте по номеру телефона", "Next you'll sign in with your phone number"),
    "Savatda hozircha mahsulot yo'q": ("В корзине пока нет товаров", "Your cart is empty"),
    "Bosh sahifadan boshlang yoki kerakli mahsulotni qidiruv orqali toping": (
        "Начните с главной страницы или найдите нужный товар через поиск", "Start from the home page or find what you need with search"),
    "Kamaytirish": ("Уменьшить", "Decrease"),
    "Ko'paytirish": ("Увеличить", "Increase"),
    "Savatga qo'shildi": ("Добавлено в корзину", "Added to cart"),
    "Mahsulot savatga qo'shildi.": ("Товар добавлен в корзину.", "Added to cart."),
    "Savatga o'tish": ("Перейти в корзину", "Go to cart"),
    "Saralanganlarga qo'shildi": ("Добавлено в избранное", "Added to favorites"),
    "Saralanganlardan olindi": ("Удалено из избранного", "Removed from favorites"),
    "Savat bo'sh.": ("Корзина пуста.", "Your cart is empty."),
    # checkout
    "Buyurtmani rasmiylashtirish": ("Оформление заказа", "Checkout"),
    "Qabul qiluvchi": ("Получатель", "Recipient"),
    "Ism": ("Имя", "Name"),
    "Telefon": ("Телефон", "Phone"),
    "Topshirish punkti": ("Пункт выдачи", "Pickup point"),
    "{market} topshirish punkti": ("Пункт выдачи {market}", "{market} pickup point"),
    "ertaga, bepul": ("завтра, бесплатно", "tomorrow, free"),
    "To'lov usuli": ("Способ оплаты", "Payment method"),
    "Qabul qilganda: naqd yoki karta orqali": ("При получении: наличными или картой", "On delivery: cash or card"),
    "Muddatli to'lov: oyiga {sum}dan": ("Рассрочка: {sum} в месяц", "Installments: {sum} a month"),
    "Sizning buyurtmangiz": ("Ваш заказ", "Your order"),
    "Buyurtma berish": ("Оформить заказ", "Place order"),
    "Demo: haqiqiy to'lov olinmaydi": ("Демо: реальная оплата не взимается", "Demo: no real payment is taken"),
    "Ismingiz": ("Ваше имя", "Your name"),
    "Topshirish punktini tanlang.": ("Выберите пункт выдачи.", "Choose a pickup point."),
    "«{title}» dan faqat {n} dona qoldi. Savatni yangilang.": (
        "Товара «{title}» осталось только {n} шт. Обновите корзину.", "Only {n} of “{title}” left. Please update your cart."),
    # login
    "Telefon raqamni kiriting": ("Введите номер телефона", "Enter your phone number"),
    "Tasdiqlash kodini SMS orqali yuboramiz": ("Мы отправим код подтверждения по SMS", "We'll send a confirmation code by SMS"),
    "Telefon raqam": ("Номер телефона", "Phone number"),
    "Kodni olish": ("Получить код", "Get code"),
    "Kodni kiriting": ("Введите код", "Enter the code"),
    "{phone} raqamiga kod yuborildi": ("Код отправлен на номер {phone}", "Code sent to {phone}"),
    "Demo: SMS o'rniga kod shu yerda ko'rsatiladi": ("Демо: вместо SMS код показан здесь", "Demo: instead of an SMS, the code is shown here"),
    "SMS kod": ("Код из SMS", "SMS code"),
    "Ismingiz (ixtiyoriy)": ("Ваше имя (необязательно)", "Your name (optional)"),
    "Raqamni o'zgartirish": ("Изменить номер", "Change number"),
    "Masalan: Aziza": ("Например: Азиза", "For example: Aziza"),
    "Telefon raqamni to'liq kiriting: +998 90 123 45 67": ("Введите номер полностью: +998 90 123 45 67", "Enter the full number: +998 90 123 45 67"),
    "Kod noto'g'ri. Qaytadan urinib ko'ring.": ("Неверный код. Попробуйте ещё раз.", "Wrong code. Please try again."),
    # buyer orders
    "Chiqish": ("Выйти", "Sign out"),
    "Buyurtma {code}": ("Заказ {code}", "Order {code}"),
    "{n} dona × {price}": ("{n} шт. × {price}", "{n} × {price}"),
    "Yo'lda": ("В пути", "On the way"),
    "Topshirildi": ("Получен", "Delivered"),
    "Qaytarildi": ("Возвращён", "Returned"),
    "Hali buyurtmalar yo'q": ("Заказов пока нет", "No orders yet"),
    "Savatga mahsulot qo'shing va buyurtma bering": ("Добавьте товары в корзину и оформите заказ", "Add products to your cart and place an order"),
    "Xarid qilish": ("За покупками", "Start shopping"),
    "Buyurtmangiz qabul qilindi": ("Ваш заказ принят", "Your order has been placed"),
    "Buyurtma raqami": ("Номер заказа", "Order number"),
    "Sotuvchiga xabar yuborildi.": ("Продавец уведомлён.", "The seller has been notified."),
    "Yetkazish": ("Доставка", "Delivery"),
    "Ertaga": ("Завтра", "Tomorrow"),
    "Xaridni davom ettirish": ("Продолжить покупки", "Continue shopping"),
    # seller cabinet
    "{market} sotuvchisi": ("Продавец {market}", "{market} seller"),
    "Mahsulotlar": ("Товары", "Products"),
    "Buyurtmalar": ("Заказы", "Orders"),
    "Analitika": ("Аналитика", "Analytics"),
    "Integratsiyalar": ("Интеграции", "Integrations"),
    "Xush kelibsiz, {name}": ("Добро пожаловать, {name}", "Welcome, {name}"),
    "Do'koningiz bo'yicha so'nggi 7 kun": ("Ваш магазин за последние 7 дней", "Your shop over the last 7 days"),
    "Savdo ko'rsatkichlari": ("Показатели продаж", "Sales figures"),
    "Sotilgan": ("Продано", "Sold"),
    "dona": ("шт.", "pcs"),
    "Tushum": ("Выручка", "Revenue"),
    "Komissiyadan keyin": ("После комиссии", "After fees"),
    "Qaytarilgan": ("Возвраты", "Returns"),
    "O'rtacha baho": ("Средняя оценка", "Average rating"),
    "Faol mahsulotlar": ("Активные товары", "Active products"),
    "Narx va qoldiqni o'zgartirish": ("Изменить цены и остатки", "Edit prices and stock"),
    "Shu hafta": ("За эту неделю", "This week"),
    "Narx tahlili": ("Анализ цен", "Price analysis"),
    "Boshqa sotuvchilar narxlari": ("Цены других продавцов", "Other sellers' prices"),
    "So'nggi buyurtmalar": ("Последние заказы", "Recent orders"),
    "Barchasi": ("Все", "See all"),
    "Mahsulot": ("Товар", "Product"),
    "Sana": ("Дата", "Date"),
    "Summa": ("Сумма", "Amount"),
    "Holat": ("Статус", "Status"),
    "order:new": ("Yangi", "Новый", "New"),
    "Yetkazildi": ("Доставлен", "Delivered"),
    "Buyurtmalar yo'q.": ("Заказов нет.", "No orders."),
    "Narx, qoldiq va holatni shu yerda o'zgartiring. Ayt-Sot boti ham shu ma'lumotlarni yangilaydi.": (
        "Меняйте здесь цены, остатки и статус. Бот Ayt-Sot обновляет те же данные.",
        "Change prices, stock and status here. The Ayt-Sot bot updates the same data."),
    "Narx, so'm": ("Цена, сум", "Price, soum"),
    "Qoldiq": ("Остаток", "Stock"),
    "Ayt-Sot orqali": ("Через Ayt-Sot", "Via Ayt-Sot"),
    "Sotuvda": ("В продаже", "On sale"),
    "Qoralama": ("Черновик", "Draft"),
    "Saqlash": ("Сохранить", "Save"),
    "Hali mahsulot yo'q. Ayt-Sot botiga rasm va ovozli xabar yuboring.": (
        "Товаров пока нет. Отправьте фото и голосовое сообщение боту Ayt-Sot.",
        "No products yet. Send a photo and a voice message to the Ayt-Sot bot."),
    "Holatni o'zgartiring: yetkazilgan va qaytarilganlar analitikaga tushadi": (
        "Меняйте статус: доставленные и возвращённые заказы попадают в аналитику",
        "Update the status: delivered and returned orders show up in analytics"),
    "Bugun": ("Сегодня", "Today"),
    "7 kun": ("7 дней", "7 days"),
    "30 kun": ("30 дней", "30 days"),
    "Savdo": ("Продажи", "Sales"),
    "Eng ko'p sotilganlar": ("Самые продаваемые", "Best sellers"),
    "Tanlangan davr bo'yicha": ("За выбранный период", "For the selected period"),
    "Sotildi": ("Продано", "Sold"),
    "{n} dona": ("{n} шт.", "{n} pcs"),
    "Bu davrda savdo yo'q.": ("За этот период продаж нет.", "No sales in this period."),
    "Boshqa sotuvchilarning o'xshash mahsulotlari bilan solishtirish": (
        "Сравнение с похожими товарами других продавцов", "Compared with similar products from other sellers"),
    "Sizning narx": ("Ваша цена", "Your price"),
    "Bozor oralig'i": ("Диапазон рынка", "Market range"),
    "O'rtacha": ("Медиана", "Median"),
    "Baho": ("Оценка", "Verdict"),
    "{n} ta o'xshash mahsulot": (("{n} похожий товар", "{n} похожих товара", "{n} похожих товаров"), ("{n} similar product", "{n} similar products")),
    "Bozor o'rtasida": ("В середине рынка", "Mid-market"),
    "Faol mahsulotlar yo'q.": ("Нет активных товаров.", "No active products."),
    "Do'koningizni Ayt-Sot botiga ulang": ("Подключите магазин к боту Ayt-Sot", "Connect your shop to the Ayt-Sot bot"),
    "Ayt-Sot integratsiyasi": ("Интеграция с Ayt-Sot", "Ayt-Sot integration"),
    "Mahsulotlarni Telegram orqali ovoz va rasm bilan qo'shing": (
        "Добавляйте товары через Telegram голосом и фото", "Add products in Telegram with a voice message and a photo"),
    "Nusxalash": ("Копировать", "Copy"),
    "Nusxalandi": ("Скопировано", "Copied"),
    "Telegram ulangan": ("Telegram подключён", "Telegram connected"),
    "Telegram hali ulanmagan": ("Telegram ещё не подключён", "Telegram not connected yet"),
    "Kalitni yangilash": ("Обновить ключ", "Regenerate key"),
    "API kalitni nusxalang": ("Скопируйте API-ключ", "Copy the API key"),
    "Telegramda Ayt-Sot botini oching va «Marketplace ulash» → {market} ni tanlang": (
        "Откройте бота Ayt-Sot в Telegram и выберите «Подключить маркетплейс» → {market}",
        "Open the Ayt-Sot bot in Telegram and choose “Connect marketplace” → {market}"),
    "Kalitni botga yuboring. Endi mahsulot qo'shish uchun rasm va ovozli xabar kifoya": (
        "Отправьте ключ боту. Теперь, чтобы добавить товар, достаточно фото и голосового сообщения",
        "Send the key to the bot. From now on, a photo and a voice message are enough to add a product"),
    "Sotuvdan olish": ("Снять с продажи", "Remove from sale"),
    "Sotuvchi kabineti": ("Кабинет продавца", "Seller cabinet"),
    "{market}da do'kon oching va uni Ayt-Sot botiga ulang": (
        "Откройте магазин на {market} и подключите его к боту Ayt-Sot", "Open a shop on {market} and connect it to the Ayt-Sot bot"),
    "Do'kon nomi": ("Название магазина", "Shop name"),
    "Do'kon ochish": ("Открыть магазин", "Open a shop"),
    "yoki": ("или", "or"),
    "Demo sotuvchi sifatida kirish": ("Войти как демо-продавец", "Sign in as the demo seller"),
    "Do'kon nomini kiriting.": ("Введите название магазина.", "Enter a shop name."),
    "Yangi API kalit yaratildi. Eskisi endi ishlamaydi.": ("Создан новый API-ключ. Старый больше не работает.", "A new API key was created. The old one no longer works."),
    "Mahsulot topilmadi.": ("Товар не найден.", "Product not found."),
    "«{title}» sotuvdan olindi.": ("«{title}» снят с продажи.", "“{title}” was removed from sale."),
    "Narx va qoldiq son bo'lishi kerak.": ("Цена и остаток должны быть числами.", "Price and stock must be numbers."),
    "«{title}» saqlandi.": ("«{title}» сохранён.", "“{title}” saved."),
    "Buyurtma #{id} holati yangilandi.": ("Статус заказа #{id} обновлён.", "Order #{id} status updated."),
    "Demo ma'lumotlari qayta yuklandi.": ("Демо-данные перезагружены.", "Demo data reloaded."),
}


def t(key, **kw):
    """Translate an Uzbek UI string (or an id key) into the current language."""
    entry = STRINGS.get(key)
    lang = get_lang()
    if entry is None:
        text = key
    elif len(entry) == 3:
        text = entry[{"uz": 0, "ru": 1, "en": 2}[lang]]
    else:
        text = {"uz": key, "ru": entry[0], "en": entry[1]}[lang]
    if isinstance(text, tuple):  # plural forms, chosen by n
        n = int(kw.get("n") or 0)
        if lang == "en":
            text = text[0 if n == 1 else 1]
        elif n % 10 == 1 and n % 100 != 11:
            text = text[0]
        elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            text = text[1]
        else:
            text = text[2]
    return text.format(**kw) if kw else text


class LanguageMiddleware:
    """Reads the visitor's language from the session for this request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.session.get("lang", "uz")
        token = _lang.set(lang if lang in CODES else "uz")
        try:
            response = self.get_response(request)
            response["Content-Language"] = get_lang()
            return response
        finally:
            _lang.reset(token)


def set_language(request, code):
    if code in CODES:
        request.session["lang"] = code
    nxt = request.GET.get("next") or request.headers.get("Referer") or "/"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = "/"
    return redirect(nxt)


# Words inside attribute values ("100% paxta", "3–8 yosh"), longest first.
VALUE_WORDS = {
    "kostyumbop mato": ("костюмная ткань", "suiting fabric"),
    "paxta mahra": ("махровый хлопок", "cotton terry"),
    "ipak ip": ("шёлковая нить", "silk thread"),
    "qo'l kashtasi": ("ручная вышивка", "hand embroidery"),
    "tabiiy charm": ("натуральная кожа", "genuine leather"),
    "tabiiy ipak": ("натуральный шёлк", "natural silk"),
    "barcha teri": ("для всех типов кожи", "all skin types"),
    "quruq teri": ("сухая кожа", "dry skin"),
    "yog'li teri": ("жирная кожа", "oily skin"),
    "rang-barang": ("разноцветный", "multicolored"),
    "2 kishilik": ("2-спальный", "double"),
    "1 kishilik": ("1-спальный", "single"),
    "paxta": ("хлопок", "cotton"),
    "atlas": ("атлас", "atlas silk"),
    "adras": ("адрас", "adras"),
    "ipak": ("шёлк", "silk"),
    "trikotaj": ("трикотаж", "knit"),
    "jun": ("шерсть", "wool"),
    "yog'och": ("дерево", "wood"),
    "zig'ir": ("лён", "linen"),
    "sopol": ("керамика", "ceramic"),
    "charm": ("кожа", "leather"),
    "asal": ("мёд", "honey"),
    "qizil": ("красный", "red"), "ko'k": ("синий", "blue"), "yashil": ("зелёный", "green"),
    "oq": ("белый", "white"), "qora": ("чёрный", "black"), "bej": ("бежевый", "beige"),
    "bordo": ("бордовый", "burgundy"), "sariq": ("жёлтый", "yellow"), "pushti": ("розовый", "pink"),
    "yosh": ("лет", "years"),
    "oy": ("мес.", "months"),
    "kun": ("дней", "days"),
    "dona": ("шт.", "pcs"),
    "sm": ("см", "cm"),
}
_VALUE_RE = re.compile(
    r"(?<![\w'])(" + "|".join(re.escape(k) for k in sorted(VALUE_WORDS, key=len, reverse=True)) + r")(?![\w'])",
    re.IGNORECASE,
)


def t_value(text):
    """Translate the known words of an attribute value; unknown words stay as they are."""
    lang = get_lang()
    if lang == "uz" or not isinstance(text, str):
        return text
    i = 0 if lang == "ru" else 1
    return _VALUE_RE.sub(lambda m: VALUE_WORDS[m.group(1).lower()][i], text)
