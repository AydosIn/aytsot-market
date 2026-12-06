"""English names for the sample catalog.

Used by the seed command and by migration 0006, which fills the English fields
of a database that was seeded before English existed (e.g. the live Neon DB).
"""

CATEGORY_EN = {
    "ayollar-kiyimi": "Women's clothing",
    "erkaklar-kiyimi": "Men's clothing",
    "bolalar": "Kids",
    "uy-tekstili": "Home textiles",
    "kulolchilik": "Ceramics and tableware",
    "hunarmandchilik": "Handicrafts",
    "oziq-ovqat": "Homemade food",
    "kosmetika": "Natural cosmetics",
}

TITLE_EN = {
    "Paxta ko'ylak, uzun yengli": "Cotton dress, long sleeves",
    "Yozgi paxta ko'ylak, gulli": "Floral summer cotton dress",
    "Atlas ko'ylak, milliy naqshli": "Atlas silk dress with a national pattern",
    "Adras ko'ylak": "Adras dress",
    "Trikotaj ko'ylak": "Knit dress",
    "Ayollar kostyumi, ikki qismli": "Women's two-piece suit",
    "Paxta ro'mol": "Cotton headscarf",
    "Erkaklar ko'ylagi, paxta": "Men's cotton shirt",
    "Chopon, an'anaviy": "Traditional chapan robe",
    "Qizlar ko'ylagi, paxta": "Girls' cotton dress",
    "Bolalar pijamasi": "Kids' pajamas",
    "To'qilgan bolalar kofta": "Knitted kids' cardigan",
    "Yog'och o'yinchoq to'plami": "Wooden toy set",
    "Paxta choyshab to'plami, 2 kishilik": "Cotton bedding set, double",
    "Ko'rpacha, qo'lda tikilgan": "Handmade kurpacha floor mattress",
    "Dasturxon, milliy naqshli": "Tablecloth with a national pattern",
    "Sochiq to'plami": "Towel set",
    "Rishton piyolasi, 6 dona": "Rishtan tea bowls, set of 6",
    "Rishton lagani, katta": "Large Rishtan serving plate",
    "Choynak, qo'lda bo'yalgan": "Hand-painted teapot",
    "Sopol kosa to'plami": "Ceramic bowl set",
    "Suzani, qo'lda tikilgan": "Hand-embroidered suzani",
    "Kashtali yostiq jildi": "Embroidered pillow cover",
    "Charm hamyon, qo'lda": "Handmade leather wallet",
    "Ipak sharf, Marg'ilon": "Margilan silk scarf",
    "Tog' asali": "Mountain honey",
    "O'rik qoqi": "Dried apricots",
    "Uy murabbosi, anjir": "Homemade fig jam",
    "Navvot, tabiiy": "Natural navat (rock sugar)",
    "Tabiiy sovun, qo'lda": "Handmade natural soap",
    "Usma moyi": "Usma oil",
    "Atirgul suvi": "Rose water",
    "Qizil paxta ko'ylak, kalta yengli": "Red cotton dress, short sleeves",
}


def shop_description(title_uz, shop):
    """(Uzbek, English) description of a sample-shop product."""
    return (f"{title_uz}. {shop} do'konidan. Sifatli mahsulot, O'zbekiston bo'ylab yetkazib berish.",
            f"{TITLE_EN.get(title_uz, title_uz)}. From {shop}. Quality product, delivery across Uzbekistan.")


def demo_description(title_uz):
    """(Uzbek, English) description of a demo-seller product."""
    return (f"{title_uz}. Uyda, sifatli matodan tikilgan. Har bir o'lcham bor.",
            f"{TITLE_EN.get(title_uz, title_uz)}. Sewn at home from quality fabric. All sizes available.")
