"""Seed initial eco-friendly categories and products if the database is empty."""
from app.database import get_database
from app.models.collections import CATEGORIES_COLLECTION, PRODUCTS_COLLECTION, utc_now
from app.utils.validators import calculate_discount_percentage, slugify


INITIAL_CATEGORIES = [
    {
        "name": "Coconut Scrubbers",
        "description": "100% natural, biodegradable coir kitchen scrubbers that clean deeply without scratching cookware.",
        "image_url": "/assets/images/prod-coconut-scrubber.jpg",
        "display_order": 1,
    },
    {
        "name": "Natural Cleaning",
        "description": "Plant-based, toxin-free household cleaners safe for babies, pets, and waterways.",
        "image_url": "/assets/images/prod-natural-cleaner.jpg",
        "display_order": 2,
    },
    {
        "name": "Eco Kitchen",
        "description": "Sustainable bamboo brushes, coconut shell bowls, and zero-waste kitchen essentials.",
        "image_url": "/assets/images/prod-bamboo-brush.jpg",
        "display_order": 3,
    },
    {
        "name": "Sustainable Living",
        "description": "Reusable beeswax wraps, organic cotton towels, and everyday plastic-free swaps.",
        "image_url": "/assets/images/prod-beeswax-wraps.jpg",
        "display_order": 4,
    },
]

INITIAL_PRODUCTS = [
    {
        "name": "Natural Coconut Coir Dish Scrubber (Pack of 5)",
        "sku": "TL-COIR-001",
        "category_name": "Coconut Scrubbers",
        "short_description": "Zero-plastic handwoven coconut husk scrubbers for grease-free, scratch-free dishwashing.",
        "description": (
            "Crafted from 100% sun-dried natural coconut fibers, our handwoven coir scrubbers cut through "
            "stubborn grease and burnt food without scratching non-stick pans, cast iron, or glassware. "
            "Naturally antibacterial, quick-drying, and completely home-compostable after 4-6 weeks of use."
        ),
        "original_price": 249.0,
        "selling_price": 179.0,
        "stock_quantity": 85,
        "low_stock_threshold": 15,
        "is_featured": True,
        "is_bestseller": True,
        "images": ["/assets/images/prod-coconut-scrubber.jpg"],
        "tags": ["coconut", "scrubber", "compostable", "zero-plastic"],
    },
    {
        "name": "Heavy-Duty Coconut Fiber Pot & Pan Scrubber (Pack of 3)",
        "sku": "TL-COIR-002",
        "category_name": "Coconut Scrubbers",
        "short_description": "Extra-dense braided coir pads engineered for tough Indian cookware and kadhais.",
        "description": (
            "Designed specifically for heavy-duty scrubbing on stainless steel, brass, and iron cookware. "
            "Bound with natural latex-free cotton twine, these sturdy scrub pads replace synthetic steel wool "
            "and microplastic-shedding green sponges."
        ),
        "original_price": 299.0,
        "selling_price": 219.0,
        "stock_quantity": 42,
        "low_stock_threshold": 10,
        "is_featured": False,
        "is_bestseller": True,
        "images": ["/assets/images/prod-coconut-scrubber.jpg"],
        "tags": ["heavy-duty", "coir", "kitchen"],
    },
    {
        "name": "Plant-Based Citrus & Neem Floor Cleaner (1 Litre)",
        "sku": "TL-CLN-003",
        "category_name": "Natural Cleaning",
        "short_description": "Biodegradable bio-enzyme floor cleaner with pure lemongrass, citrus, and neem extracts.",
        "description": (
            "Keep your floors sparkling clean and naturally insect-free without harsh phenols, bleach, or "
            "synthetic fragrances. Safe for toddlers, pets, marble, granite, and wooden flooring. "
            "100% greywater-safe formula packaged in a recyclable amber bottle."
        ),
        "original_price": 399.0,
        "selling_price": 319.0,
        "stock_quantity": 54,
        "low_stock_threshold": 12,
        "is_featured": True,
        "is_bestseller": True,
        "images": ["/assets/images/prod-natural-cleaner.jpg"],
        "tags": ["floor-cleaner", "neem", "pet-safe", "plant-based"],
    },
    {
        "name": "Herbal Soapnut & Lemon Dishwash Gel (500 ml)",
        "sku": "TL-CLN-004",
        "category_name": "Natural Cleaning",
        "short_description": "Gentle on hands, tough on oil — powered by organic reetha (soapnut) and cold-pressed lemon.",
        "description": (
            "Formulated with traditional Indian soapnut (reetha) saponins and pure lemon essential oil, "
            "this concentrated dishwash gel leaves utensils spotless with zero chemical residue. "
            "Dermatologically gentle on sensitive skin and 100% biodegradable."
        ),
        "original_price": 280.0,
        "selling_price": 225.0,
        "stock_quantity": 64,
        "low_stock_threshold": 12,
        "is_featured": True,
        "is_bestseller": False,
        "images": ["/assets/images/prod-dishwash-gel.jpg"],
        "tags": ["dishwash", "soapnut", "toxin-free"],
    },
    {
        "name": "Bamboo Long-Handle Dish Brush with Replaceable Head",
        "sku": "TL-KIT-005",
        "category_name": "Eco Kitchen",
        "short_description": "Ergonomic Moso bamboo dish brush with stiff plant-fiber sisal bristles.",
        "description": (
            "Upgrade your sink with our handcrafted Moso bamboo dish brush. Fitted with heat-resistant "
            "natural tampico and sisal bristles that stay firm in hot water. Includes 1 bonus replaceable "
            "brush head so you never throw away the handle."
        ),
        "original_price": 349.0,
        "selling_price": 259.0,
        "stock_quantity": 38,
        "low_stock_threshold": 10,
        "is_featured": True,
        "is_bestseller": True,
        "images": ["/assets/images/prod-bamboo-brush.jpg"],
        "tags": ["bamboo", "brush", "replaceable", "zero-waste"],
    },
    {
        "name": "Handcrafted Polished Coconut Shell Bowls (Set of 2)",
        "sku": "TL-KIT-006",
        "category_name": "Eco Kitchen",
        "short_description": "Upcycled natural coconut shell smoothie & salad bowls polished with organic coconut oil.",
        "description": (
            "Rescued from discarded coconut shells in South India, each bowl is hand-cut, sanded smooth, "
            "and finished with cold-pressed virgin coconut oil. No two bowls have the same grain — perfect "
            "for smoothie bowls, salads, and mindful dining."
        ),
        "original_price": 599.0,
        "selling_price": 449.0,
        "stock_quantity": 24,
        "low_stock_threshold": 8,
        "is_featured": False,
        "is_bestseller": False,
        "images": ["/assets/images/prod-coconut-bowl.jpg"],
        "tags": ["coconut-bowl", "upcycled", "artisan"],
    },
    {
        "name": "Reusable Organic Beeswax Food Wraps (Assorted Pack of 3)",
        "sku": "TL-SUS-007",
        "category_name": "Sustainable Living",
        "short_description": "Breathable plastic-cling-wrap alternative made from GOTS cotton, beeswax & jojoba oil.",
        "description": (
            "Wrap cut fruits, fresh herbs, rotis, and bowls naturally using the warmth of your hands. "
            "Washable in cool water and reusable for up to 12 months. Includes Small (20cm), Medium (26cm), "
            "and Large (33cm) botanical-print wraps."
        ),
        "original_price": 549.0,
        "selling_price": 429.0,
        "stock_quantity": 18,
        "low_stock_threshold": 10,
        "is_featured": True,
        "is_bestseller": False,
        "images": ["/assets/images/prod-beeswax-wraps.jpg"],
        "tags": ["beeswax", "reusable", "plastic-free"],
    },
    {
        "name": "Zero-Waste Eco Kitchen Starter Combo",
        "sku": "TL-CMB-008",
        "category_name": "Sustainable Living",
        "short_description": "Complete plastic-free kitchen kit: 5 Coir Scrubbers, Bamboo Brush & Soapnut Dishwash.",
        "description": (
            "Everything you need to transition to a sustainable, toxin-free kitchen in one value bundle. "
            "Includes our bestselling Pack of 5 Coconut Coir Scrubbers, Bamboo Dish Brush, and 500ml "
            "Herbal Soapnut Dishwash Gel. Ideal for gifting or starting your zero-waste journey."
        ),
        "original_price": 878.0,
        "selling_price": 649.0,
        "stock_quantity": 9,
        "low_stock_threshold": 10,
        "is_featured": True,
        "is_bestseller": True,
        "images": ["/assets/images/prod-eco-combo.png"],
        "tags": ["combo", "starter-kit", "gift", "value-pack"],
    },
]


async def seed_initial_catalog() -> dict:
    """Seed categories and sample eco-friendly products only if collections are empty."""
    db = get_database()
    now = utc_now()
    cat_count = await db[CATEGORIES_COLLECTION].count_documents({})
    prod_count = await db[PRODUCTS_COLLECTION].count_documents({})

    created_cats = 0
    created_prods = 0
    cat_map = {}

    if cat_count == 0:
        for cat in INITIAL_CATEGORIES:
            doc = {
                "name": cat["name"],
                "slug": slugify(cat["name"]),
                "description": cat["description"],
                "image_url": cat["image_url"],
                "display_order": cat["display_order"],
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
            res = await db[CATEGORIES_COLLECTION].insert_one(doc)
            cat_map[cat["name"]] = res.inserted_id
            created_cats += 1
    else:
        async for c in db[CATEGORIES_COLLECTION].find({}):
            cat_map[c["name"]] = c["_id"]

    if prod_count == 0:
        for prod in INITIAL_PRODUCTS:
            cat_name = prod["category_name"]
            cat_id = cat_map.get(cat_name)
            doc = {
                "name": prod["name"],
                "slug": slugify(prod["name"]),
                "sku": prod["sku"],
                "description": prod["description"],
                "short_description": prod["short_description"],
                "original_price": prod["original_price"],
                "selling_price": prod["selling_price"],
                "discount_percentage": calculate_discount_percentage(
                    prod["original_price"], prod["selling_price"]
                ),
                "category_id": cat_id,
                "category_name": cat_name,
                "images": prod["images"],
                "stock_quantity": prod["stock_quantity"],
                "low_stock_threshold": prod["low_stock_threshold"],
                "is_featured": prod["is_featured"],
                "is_bestseller": prod["is_bestseller"],
                "is_active": True,
                "tags": prod["tags"],
                "created_at": now,
                "updated_at": now,
            }
            await db[PRODUCTS_COLLECTION].insert_one(doc)
            created_prods += 1

    return {"categories_created": created_cats, "products_created": created_prods}
