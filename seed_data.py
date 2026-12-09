"""Starter menu written into the database on the very first run only.

Everything here becomes normal database rows: the admin can edit, replace
images for, or delete any of it. Set SEED_STARTER_MENU=0 to start empty.
"""


def _u(photo_id):
    return f"https://images.unsplash.com/{photo_id}?auto=format&fit=crop&w=800&q=70"


STARTER_MENU = [
    ("Burgers", [
        ("Classic Ember", "Flame-grilled beef patty, crisp lettuce, tomato, red onion, pickles and Ember sauce on a toasted brioche bun.", 8.90, _u("photo-1568901346375-23c9450c58cd")),
        ("Smoky BBQ Stack", "Double beef, crispy onion rings, smoked bacon and hickory BBQ glaze.", 11.50, _u("photo-1553979459-d2229ba7433b")),
        ("Smash Double", "Two thin smashed patties with caramelised edges, grilled onions and house pickles.", 10.40, _u("photo-1603064752734-4c48eff53d05")),
        ("Garden Fire (Veggie)", "Charred black-bean and sweet-potato patty, avocado, rocket and chipotle mayo.", 9.20, _u("photo-1520072959219-c595dc870360")),
    ]),
    ("Cheeseburgers", [
        ("Ember Cheeseburger", "Beef patty with melted aged cheddar, pickles, onion, ketchup and mustard.", 9.40, _u("photo-1572802419224-296b0aeee0d9")),
        ("Double Cheddar Melt", "Two patties, double cheddar, caramelised onions and garlic aioli.", 12.20, _u("photo-1586190848861-99aa4a171e90")),
        ("Blue Cheese & Bacon", "Beef patty, creamy blue cheese, crispy bacon and fig jam.", 12.80, _u("photo-1594212699903-ec8a3eca50f5")),
        ("Truffle Swiss", "Swiss cheese, sautéed mushrooms and black-truffle mayo.", 13.50, _u("photo-1565299507177-b0ac66763828")),
    ]),
    ("Chicken Burgers", [
        ("Crispy Chicken", "Buttermilk-fried chicken thigh, slaw, pickles and honey mustard.", 9.60, _u("photo-1606755962773-d324e0a13086")),
        ("Nashville Hot", "Fiery spiced fried chicken, cooling ranch, pickles and shredded lettuce.", 10.80, _u("photo-1615297928064-24977384d0da")),
        ("Grilled Chicken Avocado", "Herb-marinated grilled chicken breast, avocado, tomato and lime mayo.", 10.20, _u("photo-1521305916504-4a1121188589")),
    ]),
    ("Combo Meals", [
        ("Classic Combo", "Classic Ember burger, regular fries and a soft drink of your choice.", 13.90, _u("photo-1571091718767-18b5b1457add")),
        ("Cheese Lover Combo", "Double Cheddar Melt, cheesy fries and a soft drink.", 16.90, _u("photo-1561758033-d89a9ad46330")),
        ("Chicken Combo", "Crispy Chicken burger, sweet-potato fries and fresh lemonade.", 14.90, _u("photo-1610614819513-58e34989848b")),
    ]),
    ("Drinks", [
        ("Fresh Lemonade", "House-made lemonade with mint and a squeeze of lime.", 3.80, _u("photo-1523371054106-bbf80586c38c")),
        ("Mint Lemon Soda", "Sparkling soda with fresh mint, lime and lemon slices.", 3.50, _u("photo-1513558161293-cdaf765ed2fd")),
        ("Berry Cooler", "Strawberry and raspberry iced cooler with a hint of lime.", 4.20, _u("photo-1497534446932-c925b458314e")),
        ("Mango Smoothie", "Ripe mango blended with yogurt and a little honey.", 4.60, _u("photo-1534353473418-4cfa6c56fd38")),
        ("Cookies & Cream Shake", "Thick vanilla shake blended with chocolate cookies, topped with cream.", 4.90, _u("photo-1572490122747-3968b75cc699")),
        ("Iced Tea", "Brewed black tea with peach and lemon, served over ice.", 3.20, _u("photo-1556679343-c7306c1976bc")),
    ]),
    ("Fries", [
        ("Classic Fries", "Hand-cut potatoes, double-fried and sea-salted.", 3.50, _u("photo-1573080496219-bb080dd4f877")),
        ("Cheesy Fries", "Classic fries smothered in warm cheddar sauce and chives.", 4.90, _u("photo-1585109649139-366815a0d713")),
        ("Sweet Potato Fries", "Crispy sweet-potato fries with smoked paprika salt.", 4.50, _u("photo-1598679253544-2c97992403ea")),
    ]),
    ("Sauces", [
        ("Ember Signature Sauce", "Our secret smoky, tangy burger sauce.", 0.90, _u("photo-1779939855596-8506096e2ebe")),
        ("Garlic Aioli", "Creamy roasted-garlic mayonnaise.", 0.90, _u("photo-1758700835219-0422fdc4dd54")),
        ("Hickory BBQ", "Sweet and smoky barbecue dip.", 0.90, _u("photo-1767065703660-7f14b6e29210")),
        ("Smoky Tomato Ketchup", "Slow-cooked tomato ketchup with a touch of smoked paprika.", 0.90, _u("photo-1472476443507-c7a5948772fc")),
        ("Sauce Trio", "Can't decide? Pick any three of our house sauces.", 2.20, _u("photo-1734989435134-7e4885259231")),
    ]),
]
