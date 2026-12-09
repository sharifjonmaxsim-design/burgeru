"""Boshlangʻich menyu: faqat birinchi ishga tushirishda bazaga yoziladi.

Bu yerdagi hamma narsa oddiy bazaviy yozuvga aylanadi: admin ularni
tahrirlashi, rasmini almashtirishi yoki oʻchirishi mumkin.
Boʻsh menyu bilan boshlash uchun SEED_STARTER_MENU=0 qiling.
"""


def _u(photo_id):
    return f"https://images.unsplash.com/{photo_id}?auto=format&fit=crop&w=800&q=70"


# (kategoriya_uz, kategoriya_en, [(nom_uz, tavsif_uz, nom_en, tavsif_en, narx, rasm), ...])
# Inglizcha matnlar oldingi (inglizcha) versiyadan qolgan bazalarni bir marta
# oʻzbekchaga oʻtkazish uchun saqlangan: admin oʻzgartirgan yozuvlarga tegilmaydi.
MENU = [
    ("Burgerlar", "Burgers", [
        ("Klassik Ember", "Olovda pishirilgan mol goʻshti kotleti, salat bargi, pomidor, qizil piyoz, tuzlangan bodring va Ember sousi, qovurilgan bulochkada.",
         "Classic Ember", "Flame-grilled beef patty, crisp lettuce, tomato, red onion, pickles and Ember sauce on a toasted brioche bun.", 8.90, _u("photo-1568901346375-23c9450c58cd")),
        ("Dudlangan BBQ", "Ikki qavat mol goʻshti, qarsildoq piyoz halqalari, dudlangan bekon va BBQ sousi.",
         "Smoky BBQ Stack", "Double beef, crispy onion rings, smoked bacon and hickory BBQ glaze.", 11.50, _u("photo-1553979459-d2229ba7433b")),
        ("Smash Dabl", "Chetlari qizartirilgan ikkita yupqa kotlet, qovurilgan piyoz va uy usulidagi bodring.",
         "Smash Double", "Two thin smashed patties with caramelised edges, grilled onions and house pickles.", 10.40, _u("photo-1603064752734-4c48eff53d05")),
        ("Vegetarian burger", "Loviya va batat kotleti, avokado, rukkola va chipotle mayonezi.",
         "Garden Fire (Veggie)", "Charred black-bean and sweet-potato patty, avocado, rocket and chipotle mayo.", 9.20, _u("photo-1520072959219-c595dc870360")),
    ]),
    ("Chizburgerlar", "Cheeseburgers", [
        ("Ember chizburger", "Mol goʻshti kotleti, eritilgan cheddar pishlogʻi, bodring, piyoz, ketchup va xantal.",
         "Ember Cheeseburger", "Beef patty with melted aged cheddar, pickles, onion, ketchup and mustard.", 9.40, _u("photo-1572802419224-296b0aeee0d9")),
        ("Dabl cheddar", "Ikkita kotlet, ikki qavat cheddar, karamellangan piyoz va sarimsoqli sous.",
         "Double Cheddar Melt", "Two patties, double cheddar, caramelised onions and garlic aioli.", 12.20, _u("photo-1586190848861-99aa4a171e90")),
        ("Koʻk pishloq va bekon", "Mol goʻshti kotleti, kremli koʻk pishloq, qarsildoq bekon va anjir murabbosi.",
         "Blue Cheese & Bacon", "Beef patty, creamy blue cheese, crispy bacon and fig jam.", 12.80, _u("photo-1594212699903-ec8a3eca50f5")),
        ("Tryufelli Shveysar", "Shveysar pishlogʻi, qovurilgan qoʻziqorin va qora tryufelli mayonez.",
         "Truffle Swiss", "Swiss cheese, sautéed mushrooms and black-truffle mayo.", 13.50, _u("photo-1565299507177-b0ac66763828")),
    ]),
    ("Tovuqli burgerlar", "Chicken Burgers", [
        ("Qarsildoq tovuq", "Qaymoqda marinadlangan qovurilgan tovuq, karam salati, bodring va asalli xantal.",
         "Crispy Chicken", "Buttermilk-fried chicken thigh, slaw, pickles and honey mustard.", 9.60, _u("photo-1606755962773-d324e0a13086")),
        ("Achchiq Nashvill", "Achchiq ziravorli qovurilgan tovuq, ranch sousi, bodring va salat bargi.",
         "Nashville Hot", "Fiery spiced fried chicken, cooling ranch, pickles and shredded lettuce.", 10.80, _u("photo-1615297928064-24977384d0da")),
        ("Grill tovuq va avokado", "Koʻkatlarda marinadlangan grill tovuq filesi, avokado, pomidor va laymli mayonez.",
         "Grilled Chicken Avocado", "Herb-marinated grilled chicken breast, avocado, tomato and lime mayo.", 10.20, _u("photo-1521305916504-4a1121188589")),
    ]),
    ("Kombo setlar", "Combo Meals", [
        ("Klassik kombo", "Klassik Ember burger, kartoshka fri va istalgan ichimlik.",
         "Classic Combo", "Classic Ember burger, regular fries and a soft drink of your choice.", 13.90, _u("photo-1571091718767-18b5b1457add")),
        ("Pishloqsevarlar kombosi", "Dabl cheddar burger, pishloqli fri va ichimlik.",
         "Cheese Lover Combo", "Double Cheddar Melt, cheesy fries and a soft drink.", 16.90, _u("photo-1561758033-d89a9ad46330")),
        ("Tovuqli kombo", "Qarsildoq tovuq burger, batat fri va yangi limonad.",
         "Chicken Combo", "Crispy Chicken burger, sweet-potato fries and fresh lemonade.", 14.90, _u("photo-1610614819513-58e34989848b")),
    ]),
    ("Ichimliklar", "Drinks", [
        ("Yangi limonad", "Yalpiz va laym qoʻshilgan uy limonadi.",
         "Fresh Lemonade", "House-made lemonade with mint and a squeeze of lime.", 3.80, _u("photo-1523371054106-bbf80586c38c")),
        ("Yalpizli limon gazli suvi", "Yangi yalpiz, laym va limon boʻlakchalari bilan gazli ichimlik.",
         "Mint Lemon Soda", "Sparkling soda with fresh mint, lime and lemon slices.", 3.50, _u("photo-1513558161293-cdaf765ed2fd")),
        ("Rezavor sovutgich", "Qulupnay va malinali muzdek ichimlik, laym taʼmi bilan.",
         "Berry Cooler", "Strawberry and raspberry iced cooler with a hint of lime.", 4.20, _u("photo-1497534446932-c925b458314e")),
        ("Mango smuzi", "Pishgan mango, yogurt va ozgina asal.",
         "Mango Smoothie", "Ripe mango blended with yogurt and a little honey.", 4.60, _u("photo-1534353473418-4cfa6c56fd38")),
        ("Pechenyeli milkshake", "Shokoladli pechenye qoʻshilgan quyuq vanilli kokteyl, qaymoq bilan.",
         "Cookies & Cream Shake", "Thick vanilla shake blended with chocolate cookies, topped with cream.", 4.90, _u("photo-1572490122747-3968b75cc699")),
        ("Muzli choy", "Shaftoli va limonli qora choy, muz bilan.",
         "Iced Tea", "Brewed black tea with peach and lemon, served over ice.", 3.20, _u("photo-1556679343-c7306c1976bc")),
    ]),
    ("Kartoshka fri", "Fries", [
        ("Klassik fri", "Qoʻlda toʻgʻralgan, ikki marta qovurilgan va dengiz tuzi sepilgan kartoshka.",
         "Classic Fries", "Hand-cut potatoes, double-fried and sea-salted.", 3.50, _u("photo-1573080496219-bb080dd4f877")),
        ("Pishloqli fri", "Issiq cheddar sousi va koʻk piyoz bilan klassik fri.",
         "Cheesy Fries", "Classic fries smothered in warm cheddar sauce and chives.", 4.90, _u("photo-1585109649139-366815a0d713")),
        ("Batat fri", "Dudlangan paprikali tuz bilan qarsildoq batat fri.",
         "Sweet Potato Fries", "Crispy sweet-potato fries with smoked paprika salt.", 4.50, _u("photo-1598679253544-2c97992403ea")),
    ]),
    ("Souslar", "Sauces", [
        ("Ember maxsus sousi", "Bizning sirli, dudlangan va nordon burger sousimiz.",
         "Ember Signature Sauce", "Our secret smoky, tangy burger sauce.", 0.90, _u("photo-1779939855596-8506096e2ebe")),
        ("Sarimsoqli sous", "Qovurilgan sarimsoqli kremli mayonez.",
         "Garlic Aioli", "Creamy roasted-garlic mayonnaise.", 0.90, _u("photo-1758700835219-0422fdc4dd54")),
        ("BBQ sousi", "Shirin va dudlangan barbekyu sousi.",
         "Hickory BBQ", "Sweet and smoky barbecue dip.", 0.90, _u("photo-1767065703660-7f14b6e29210")),
        ("Dudlangan ketchup", "Sekin qaynatilgan pomidor ketchupi, dudlangan paprika bilan.",
         "Smoky Tomato Ketchup", "Slow-cooked tomato ketchup with a touch of smoked paprika.", 0.90, _u("photo-1472476443507-c7a5948772fc")),
        ("Uchta sous", "Tanlay olmayapsizmi? Istalgan uchta sousimizni tanlang.",
         "Sauce Trio", "Can't decide? Pick any three of our house sauces.", 2.20, _u("photo-1734989435134-7e4885259231")),
    ]),
]

# Birinchi ishga tushirishda yoziladigan oʻzbekcha menyu.
STARTER_MENU = [
    (cat_uz, [(n_uz, d_uz, price, img) for (n_uz, d_uz, _n_en, _d_en, price, img) in items])
    for (cat_uz, _cat_en, items) in MENU
]

# Eski inglizcha standart sozlamalar -> oʻzbekcha (faqat oʻzgartirilmagan boʻlsa almashtiriladi).
LEGACY_SETTINGS = {
    "tagline": ("Flame-grilled burgers, hand-cut fries and house-made sauces since 2014.",
                "2014-yildan beri olovda pishirilgan burgerlar, qoʻlda toʻgʻralgan fri va uy souslari."),
    "address": ("24 Grill Street, Downtown", "Grill koʻchasi 24, shahar markazi"),
    "hours": ("Mon–Sun · 11:00 – 23:00", "Du–Ya · 11:00 – 23:00"),
}
