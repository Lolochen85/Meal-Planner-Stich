"""Vercel Serverless Function Handler for Weekly Meal Planner API"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone
import os
import uuid
import re
from fractions import Fraction

# Mangum adapter for serverless
from mangum import Mangum

# FastAPI App
app = FastAPI(title="Weekly Meal Planner API", version="1.0.0")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MongoDB Connection
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "meal_planner_db")

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

# Collections
fridge_items_collection = db["fridge_items"]
pantry_items_collection = db["pantry_items"]
freezer_items_collection = db["freezer_items"]
recipes_collection = db["recipes"]
meal_plans_collection = db["meal_plans"]
users_collection = db["users"]

# ==================== PYDANTIC MODELS ====================

class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FridgeItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"item_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    name: str
    quantity: str
    category: Optional[str] = "Other"
    expiry_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PantryItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"pantry_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    name: str
    quantity: str
    category: Optional[str] = "Pantry"
    best_before_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FreezerItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"freezer_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    name: str
    quantity: str
    category: Optional[str] = "Frozen"
    frozen_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Recipe(BaseModel):
    recipe_id: str = Field(default_factory=lambda: f"recipe_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    name: str
    batch_group: Optional[str] = None
    description: str
    prep_time: str
    cook_time: str
    servings: int
    servings_notes: str = "Standard adult portions"
    protein_per_serving: str = "30g+"
    ingredients: List[Dict[str, Any]]
    instructions: List[str]
    cuisine: Optional[str] = None
    category: str = "Other"
    is_user_created: bool = False
    is_batch_cooking: bool = False
    batch_base_id: Optional[str] = None
    batch_yield: Optional[str] = None
    is_freezable: bool = False
    tags: List[str] = []
    image_url: str = "https://images.unsplash.com/photo-1546069901-ba9599a7e63c"
    meal_type: str = "dinner"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MealPlan(BaseModel):
    plan_id: str = Field(default_factory=lambda: f"plan_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    week_start_date: str
    meals: Dict[str, Optional[str]]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ==================== DEFAULT USER ====================

DEFAULT_USER = User(
    user_id="default_user",
    email="user@mealplanner.local",
    name="Meal Planner User"
)

async def get_default_user() -> User:
    existing = await users_collection.find_one({"user_id": DEFAULT_USER.user_id})
    if not existing:
        await users_collection.insert_one(DEFAULT_USER.dict())
    return DEFAULT_USER

async def authenticate_request(request: Request) -> User:
    return await get_default_user()

# ==================== AUTH ENDPOINTS ====================

@app.get("/api/auth/me")
async def get_current_user(request: Request):
    user = await get_default_user()
    return user.dict()

@app.post("/api/auth/logout")
async def logout(request: Request):
    return {"message": "Logged out successfully"}

# ==================== FRIDGE ITEMS ====================

@app.get("/api/fridge-items")
async def get_fridge_items(request: Request):
    user = await authenticate_request(request)
    items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/fridge-items")
async def create_fridge_item(item: FridgeItem, request: Request):
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await fridge_items_collection.insert_one(item.dict())
    return item

@app.put("/api/fridge-items/{item_id}")
async def update_fridge_item(item_id: str, item: FridgeItem, request: Request):
    user = await authenticate_request(request)
    result = await fridge_items_collection.update_one(
        {"item_id": item_id, "user_id": user.user_id},
        {"$set": item.dict(exclude={"item_id", "user_id", "created_at"})}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item updated successfully"}

@app.delete("/api/fridge-items/{item_id}")
async def delete_fridge_item(item_id: str, request: Request):
    user = await authenticate_request(request)
    result = await fridge_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# ==================== PANTRY ITEMS ====================

@app.get("/api/pantry-items")
async def get_pantry_items(request: Request):
    user = await authenticate_request(request)
    items = await pantry_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/pantry-items")
async def create_pantry_item(item: PantryItem, request: Request):
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await pantry_items_collection.insert_one(item.dict())
    return item

@app.put("/api/pantry-items/{item_id}")
async def update_pantry_item(item_id: str, item: PantryItem, request: Request):
    user = await authenticate_request(request)
    result = await pantry_items_collection.update_one(
        {"item_id": item_id, "user_id": user.user_id},
        {"$set": item.dict(exclude={"item_id", "user_id", "created_at"})}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item updated successfully"}

@app.delete("/api/pantry-items/{item_id}")
async def delete_pantry_item(item_id: str, request: Request):
    user = await authenticate_request(request)
    result = await pantry_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# ==================== FREEZER ITEMS ====================

@app.get("/api/freezer-items")
async def get_freezer_items(request: Request):
    user = await authenticate_request(request)
    items = await freezer_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/freezer-items")
async def create_freezer_item(item: FreezerItem, request: Request):
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await freezer_items_collection.insert_one(item.dict())
    return item

@app.put("/api/freezer-items/{item_id}")
async def update_freezer_item(item_id: str, item: FreezerItem, request: Request):
    user = await authenticate_request(request)
    result = await freezer_items_collection.update_one(
        {"item_id": item_id, "user_id": user.user_id},
        {"$set": item.dict(exclude={"item_id", "user_id", "created_at"})}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item updated successfully"}

@app.delete("/api/freezer-items/{item_id}")
async def delete_freezer_item(item_id: str, request: Request):
    user = await authenticate_request(request)
    result = await freezer_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# ==================== RECIPES ====================

@app.get("/api/recipes")
async def get_recipes(request: Request, category: Optional[str] = None):
    user = await authenticate_request(request)
    query = {"$or": [{"user_id": None}, {"user_id": user.user_id}]}
    if category:
        query["category"] = category
    recipes = await recipes_collection.find(query, {"_id": 0}).to_list(length=None)
    return recipes

@app.get("/api/recipes/categories")
async def get_recipe_categories(request: Request):
    await authenticate_request(request)
    categories = await recipes_collection.distinct("category", {"user_id": None})
    return {"categories": categories}

@app.get("/api/recipes/{recipe_id}")
async def get_recipe(recipe_id: str, request: Request):
    await authenticate_request(request)
    recipe = await recipes_collection.find_one({"recipe_id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe

@app.post("/api/recipes")
async def create_recipe(recipe: Recipe, request: Request):
    user = await authenticate_request(request)
    recipe.user_id = user.user_id
    recipe.is_user_created = True
    await recipes_collection.insert_one(recipe.dict())
    return recipe

@app.delete("/api/recipes/{recipe_id}")
async def delete_recipe(recipe_id: str, request: Request):
    user = await authenticate_request(request)
    result = await recipes_collection.delete_one({"recipe_id": recipe_id, "user_id": user.user_id, "is_user_created": True})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Recipe not found or not deletable")
    return {"message": "Recipe deleted successfully"}

# ==================== MEAL PLANS ====================

@app.get("/api/meal-plans")
async def get_meal_plans(request: Request, week_start_date: Optional[str] = None):
    user = await authenticate_request(request)
    query = {"user_id": user.user_id}
    if week_start_date:
        query["week_start_date"] = week_start_date
    plans = await meal_plans_collection.find(query, {"_id": 0}).to_list(length=None)
    return plans

@app.post("/api/meal-plans")
async def create_meal_plan(request: Request):
    user = await authenticate_request(request)
    body = await request.json()
    
    plan = MealPlan(
        week_start_date=body['week_start_date'],
        meals=body['meals'],
        user_id=user.user_id
    )
    
    existing = await meal_plans_collection.find_one(
        {"user_id": user.user_id, "week_start_date": plan.week_start_date},
        {"_id": 0}
    )
    
    if existing:
        await meal_plans_collection.update_one(
            {"user_id": user.user_id, "week_start_date": plan.week_start_date},
            {"$set": {"meals": plan.meals}}
        )
        return {"message": "Meal plan updated successfully", "plan": plan.dict()}
    else:
        await meal_plans_collection.insert_one(plan.dict())
        return {"message": "Meal plan created successfully", "plan": plan.dict()}

@app.delete("/api/meal-plans/{plan_id}")
async def delete_meal_plan(plan_id: str, request: Request):
    user = await authenticate_request(request)
    result = await meal_plans_collection.delete_one({"plan_id": plan_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Meal plan not found")
    return {"message": "Meal plan deleted successfully"}

# ==================== SHOPPING LIST HELPER FUNCTIONS ====================

def clean_ingredient_name(name: str) -> tuple:
    """Clean ingredient name by removing preparation instructions."""
    original = name
    name = name.lower().strip()
    
    abbreviations = {
        'avo': 'avocado', 'veg': 'vegetable', 'choc': 'chocolate',
        'tom': 'tomato', 'parm': 'parmesan', 'mozz': 'mozzarella',
        'cuke': 'cucumber', 'zuke': 'courgette', 'spud': 'potato',
        'cauli': 'cauliflower', 'broc': 'broccoli',
    }
    for abbr, full in abbreviations.items():
        if name == abbr or name.startswith(abbr + ' ') or name.startswith(abbr + ','):
            name = name.replace(abbr, full, 1)
    
    prep_separators = [', ', ' - ', ' – ']
    for sep in prep_separators:
        if sep in name:
            name = name.split(sep)[0]
    
    prep_patterns = [
        r'\bstoned\b', r'\bpitted\b', r'\bseeded\b', r'\bdeseeded\b',
        r'\bchopped\b', r'\bsliced\b', r'\bdiced\b', r'\bminced\b',
        r'\bgrated\b', r'\bshredded\b', r'\bcrushed\b', r'\bmashed\b',
        r'\broughly\b', r'\bfinely\b', r'\bthinly\b', r'\bcoarsely\b',
        r'\bpeeled\b', r'\btrimmed\b', r'\bcored\b', r'\bhalved\b',
        r'\bquartered\b', r'\bcubed\b', r'\bjulienned\b',
        r'\bto serve\b', r'\bfor serving\b', r'\bto garnish\b',
        r'\bcut into.*', r'\bbroken into.*', r'\btorn into.*',
        r'\bfresh\b', r'\bdried\b', r'\bfrozen\b', r'\bthawed\b',
        r'\braw\b', r'\bcooked\b', r'\broasted\b', r'\btoasted\b',
        r'\bsoftened\b', r'\bmelted\b', r'\broom temperature\b',
        r'\bat room temp.*', r'\bwarm\b', r'\bcold\b', r'\bchilled\b',
        r'\bripe\b', r'\boverr?ipe\b', r'\bunripe\b',
        r'\blarge\b', r'\bmedium\b', r'\bsmall\b', r'\bbaby\b',
        r'\bwhole\b', r'\bhalf\b', r'\bhalves\b',
        r'\boptional\b', r'\bto taste\b',
        r'\bplus extra.*', r'\bextra for.*',
    ]
    for pattern in prep_patterns:
        name = re.sub(pattern, '', name, flags=re.IGNORECASE)
    
    name = re.sub(r'\([^)]*\)', '', name)
    name = re.sub(r'\b(a|an|the)\b', '', name, flags=re.IGNORECASE)
    name = re.sub(r'\bof\b', '', name)
    name = re.sub(r'[,;]+$', '', name)
    name = ' '.join(name.split())
    
    display_name = name.capitalize() if name else original.capitalize()
    return (name, display_name)

def normalize_for_matching(name: str) -> str:
    """Further normalize name for matching similar ingredients."""
    name = name.lower().strip()
    
    if name.endswith('oes'):
        name = name[:-2]
    elif name.endswith('ies'):
        name = name[:-3] + 'y'
    elif name.endswith('ves'):
        name = name[:-3] + 'f'
    elif name.endswith('s') and not name.endswith('ss'):
        name = name[:-1]
    
    synonyms = {
        'spring onion': 'green onion', 'scallion': 'green onion',
        'coriander': 'cilantro', 'courgette': 'zucchini',
        'aubergine': 'eggplant', 'capsicum': 'bell pepper',
        'rocket': 'arugula', 'prawns': 'shrimp',
    }
    for syn, standard in synonyms.items():
        if syn in name:
            name = name.replace(syn, standard)
    
    return name

def categorize_for_shopping(name: str) -> str:
    """Categorize ingredient for shopping list sections."""
    name_lower = name.lower()
    
    produce_veg = ['tomato', 'onion', 'garlic', 'pepper', 'carrot', 'potato', 
                   'lettuce', 'spinach', 'kale', 'cabbage', 'broccoli', 'cauliflower',
                   'courgette', 'zucchini', 'aubergine', 'eggplant', 'mushroom',
                   'cucumber', 'celery', 'leek', 'spring onion', 'shallot',
                   'asparagus', 'bean', 'pea', 'sweetcorn', 'corn', 'squash',
                   'pumpkin', 'beetroot', 'radish', 'turnip', 'parsnip', 'swede',
                   'fennel', 'artichoke', 'avocado', 'chilli', 'ginger', 'sweet potato']
    produce_fruit = ['lemon', 'lime', 'orange', 'apple', 'banana', 'mango', 
                     'pineapple', 'strawberr', 'blueberr', 'raspberr', 'grape',
                     'melon', 'peach', 'plum', 'pear', 'cherry', 'fig', 'kiwi',
                     'pomegranate', 'passion fruit', 'coconut', 'berries']
    fresh_herbs = ['basil', 'parsley', 'cilantro', 'coriander', 'mint', 'dill',
                   'chive', 'thyme', 'rosemary', 'sage', 'oregano', 'tarragon',
                   'bay leaf', 'bay leaves']
    
    if any(v in name_lower for v in produce_veg):
        return 'Fresh Vegetables'
    if any(f in name_lower for f in produce_fruit):
        return 'Fresh Fruit'
    if any(h in name_lower for h in fresh_herbs):
        return 'Fresh Herbs'
    
    meat = ['chicken', 'beef', 'pork', 'lamb', 'turkey', 'duck', 'bacon', 
            'ham', 'sausage', 'mince', 'steak', 'fillet', 'breast', 'thigh',
            'wing', 'drumstick', 'chorizo', 'prosciutto', 'pancetta', 'salami']
    if any(m in name_lower for m in meat):
        return 'Meat & Poultry'
    
    fish = ['fish', 'salmon', 'tuna', 'cod', 'prawn', 'shrimp', 'mussel',
            'crab', 'lobster', 'mackerel', 'sardine', 'anchov', 'haddock',
            'tilapia', 'sea bass', 'trout', 'halibut', 'scallop', 'squid']
    if any(f in name_lower for f in fish):
        return 'Fish & Seafood'
    
    dairy = ['milk', 'cream', 'cheese', 'yogurt', 'yoghurt', 'butter', 'egg',
             'creme fraiche', 'mascarpone', 'ricotta', 'mozzarella', 'parmesan',
             'cheddar', 'feta', 'halloumi', 'brie', 'goat cheese']
    if any(d in name_lower for d in dairy):
        return 'Dairy & Eggs'
    
    bakery = ['bread', 'roll', 'baguette', 'ciabatta', 'tortilla', 'wrap',
              'pitta', 'pita', 'naan', 'flatbread', 'croissant', 'brioche']
    if any(b in name_lower for b in bakery):
        return 'Bakery'
    
    grains = ['pasta', 'spaghetti', 'penne', 'fusilli', 'tagliatelle', 'linguine',
              'lasagne', 'noodle', 'rice', 'risotto', 'quinoa', 'couscous',
              'bulgur', 'barley', 'oat', 'polenta', 'orzo', 'gnocchi']
    if any(g in name_lower for g in grains):
        return 'Pasta, Rice & Grains'
    
    canned = ['tinned', 'canned', 'can of', 'tin of', 'passata', 'chopped tomato',
              'coconut milk', 'chickpea', 'kidney bean', 'black bean', 'lentil']
    if any(c in name_lower for c in canned):
        return 'Canned & Jarred'
    
    condiments = ['oil', 'olive oil', 'vegetable oil', 'vinegar', 'soy sauce',
                  'worcestershire', 'fish sauce', 'oyster sauce', 'ketchup',
                  'mayonnaise', 'mustard', 'honey', 'maple syrup', 'tahini',
                  'harissa', 'pesto', 'miso', 'sriracha', 'hot sauce']
    if any(c in name_lower for c in condiments):
        return 'Oils & Condiments'
    
    spices = ['salt', 'pepper', 'cumin', 'paprika', 'turmeric', 'cinnamon',
              'nutmeg', 'cardamom', 'garam masala', 'curry', 'chilli powder',
              'cayenne', 'mixed spice', 'five spice', 'oregano dried']
    if any(s in name_lower for s in spices):
        return 'Spices & Seasonings'
    
    baking = ['flour', 'sugar', 'baking powder', 'baking soda', 'bicarbonate',
              'yeast', 'vanilla', 'cocoa', 'chocolate']
    if any(b in name_lower for b in baking):
        return 'Baking'
    
    nuts = ['almond', 'walnut', 'cashew', 'pistachio', 'pecan', 'hazelnut',
            'peanut', 'pine nut', 'sesame', 'sunflower seed', 'pumpkin seed']
    if any(n in name_lower for n in nuts):
        return 'Nuts & Seeds'
    
    if 'stock' in name_lower or 'broth' in name_lower or 'bouillon' in name_lower:
        return 'Stock & Broth'
    
    return 'Other'

def parse_quantity(qty_str: str) -> tuple:
    """Parse a quantity string into (amount, unit)."""
    if not qty_str:
        return (None, '')
    
    qty_str = qty_str.strip()
    fraction_map = {'½': 0.5, '¼': 0.25, '¾': 0.75, '⅓': 0.333, '⅔': 0.667, '⅛': 0.125}
    for frac, val in fraction_map.items():
        if frac in qty_str:
            match = re.match(rf'^(\d+)\s*{frac}', qty_str)
            if match:
                whole = float(match.group(1))
                qty_str = qty_str.replace(match.group(0), str(whole + val))
            else:
                qty_str = qty_str.replace(frac, str(val))
    
    pattern = r'^([\d./]+(?:\s*[\d./]+)?)\s*(.*)$'
    match = re.match(pattern, qty_str)
    
    if match:
        num_str = match.group(1).strip()
        unit = match.group(2).strip().lower()
        
        try:
            if '/' in num_str:
                parts = num_str.split()
                total = 0
                for part in parts:
                    if '/' in part:
                        total += float(Fraction(part))
                    else:
                        total += float(part)
                return (total, unit)
            else:
                return (float(num_str), unit)
        except (ValueError, ZeroDivisionError):
            return (None, qty_str)
    
    return (None, qty_str)

def normalize_unit(unit: str) -> tuple:
    """Normalize units to a standard form."""
    unit = unit.lower().strip()
    
    weight_map = {
        'kg': ('g', 1000), 'kilogram': ('g', 1000), 'kilograms': ('g', 1000),
        'g': ('g', 1), 'gram': ('g', 1), 'grams': ('g', 1),
        'oz': ('g', 28.35), 'ounce': ('g', 28.35), 'ounces': ('g', 28.35),
        'lb': ('g', 453.6), 'lbs': ('g', 453.6), 'pound': ('g', 453.6), 'pounds': ('g', 453.6),
    }
    
    volume_map = {
        'l': ('ml', 1000), 'litre': ('ml', 1000), 'litres': ('ml', 1000), 
        'liter': ('ml', 1000), 'liters': ('ml', 1000),
        'ml': ('ml', 1), 'millilitre': ('ml', 1), 'millilitres': ('ml', 1),
        'tbsp': ('tbsp', 1), 'tablespoon': ('tbsp', 1), 'tablespoons': ('tbsp', 1),
        'tsp': ('tsp', 1), 'teaspoon': ('tsp', 1), 'teaspoons': ('tsp', 1),
        'cup': ('cup', 1), 'cups': ('cup', 1),
    }
    
    count_map = {
        'tin': ('tin', 1), 'tins': ('tin', 1), 'can': ('tin', 1), 'cans': ('tin', 1),
        'pack': ('pack', 1), 'packs': ('pack', 1), 'packet': ('pack', 1), 'packets': ('pack', 1),
        'bunch': ('bunch', 1), 'bunches': ('bunch', 1),
        'clove': ('clove', 1), 'cloves': ('clove', 1),
        'slice': ('slice', 1), 'slices': ('slice', 1),
        'piece': ('piece', 1), 'pieces': ('piece', 1),
        'sprig': ('sprig', 1), 'sprigs': ('sprig', 1),
        'handful': ('handful', 1), 'handfuls': ('handful', 1),
    }
    
    for unit_map in [weight_map, volume_map, count_map]:
        if unit in unit_map:
            return unit_map[unit]
    
    return (unit, 1)

def format_quantity(amount: float, unit: str) -> str:
    """Format a quantity nicely for display."""
    if amount is None:
        return unit if unit else "to taste"
    
    if unit == 'g' and amount >= 1000:
        amount = amount / 1000
        unit = 'kg'
    elif unit == 'ml' and amount >= 1000:
        amount = amount / 1000
        unit = 'L'
    
    if amount == int(amount):
        amount_str = str(int(amount))
    elif amount < 1:
        if abs(amount - 0.5) < 0.01:
            amount_str = '½'
        elif abs(amount - 0.25) < 0.01:
            amount_str = '¼'
        elif abs(amount - 0.75) < 0.01:
            amount_str = '¾'
        elif abs(amount - 0.333) < 0.01:
            amount_str = '⅓'
        elif abs(amount - 0.667) < 0.01:
            amount_str = '⅔'
        else:
            amount_str = f"{amount:.1f}"
    else:
        if abs(amount - int(amount) - 0.5) < 0.01:
            amount_str = f"{int(amount)}½"
        else:
            amount_str = f"{amount:.1f}" if amount != int(amount) else str(int(amount))
    
    if unit:
        return f"{amount_str} {unit}"
    else:
        return amount_str

# ==================== SHOPPING LIST ====================

@app.post("/api/shopping-list/generate")
async def generate_shopping_list(request: Request, body: Dict[str, str]):
    """Generate shopping list based on meal plan and inventory."""
    user = await authenticate_request(request)
    week_start_date = body.get("week_start_date")
    
    if not week_start_date:
        raise HTTPException(status_code=400, detail="week_start_date is required")
    
    meal_plan = await meal_plans_collection.find_one(
        {"user_id": user.user_id, "week_start_date": week_start_date},
        {"_id": 0}
    )
    
    if not meal_plan:
        raise HTTPException(status_code=404, detail="No meal plan found for this week")
    
    recipe_ids = set()
    for day, recipe_id in meal_plan["meals"].items():
        if recipe_id:
            if isinstance(recipe_id, dict):
                recipe_id = recipe_id.get('recipe_id', None)
            if recipe_id and isinstance(recipe_id, str):
                recipe_ids.add(recipe_id)
    
    if not recipe_ids:
        raise HTTPException(status_code=400, detail="No recipes planned for this week")
    
    recipes = await recipes_collection.find(
        {"recipe_id": {"$in": list(recipe_ids)}},
        {"_id": 0}
    ).to_list(length=None)
    
    aggregated = {}
    
    for recipe in recipes:
        for ingredient in recipe.get("ingredients", []):
            orig_name = ingredient.get("name", "").strip()
            qty_str = ingredient.get("quantity", "")
            
            clean_name, display_name = clean_ingredient_name(orig_name)
            match_key = normalize_for_matching(clean_name)
            category = categorize_for_shopping(clean_name)
            
            amount, unit = parse_quantity(qty_str)
            norm_unit, multiplier = normalize_unit(unit)
            
            if match_key not in aggregated:
                aggregated[match_key] = {
                    "display_name": display_name,
                    "quantities": {},
                    "category": category,
                    "unparseable": []
                }
            
            if amount is not None:
                base_amount = amount * multiplier
                if norm_unit in aggregated[match_key]["quantities"]:
                    aggregated[match_key]["quantities"][norm_unit] += base_amount
                else:
                    aggregated[match_key]["quantities"][norm_unit] = base_amount
            else:
                if qty_str and qty_str not in aggregated[match_key]["unparseable"]:
                    aggregated[match_key]["unparseable"].append(qty_str)
    
    needed_ingredients = {}
    for match_key, data in aggregated.items():
        qty_parts = []
        for unit, amount in data["quantities"].items():
            qty_parts.append(format_quantity(amount, unit))
        
        for unparsed in data["unparseable"]:
            if unparsed and unparsed not in qty_parts:
                qty_parts.append(unparsed)
        
        combined_qty = " + ".join(qty_parts) if qty_parts else "some"
        
        needed_ingredients[match_key] = {
            "name": data["display_name"],
            "quantity": combined_qty,
            "category": data["category"]
        }
    
    # Get inventory items
    fridge_items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    fridge_items_map = {normalize_for_matching(clean_ingredient_name(item["name"])[0]): item for item in fridge_items}

    pantry_items = await pantry_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    pantry_items_map = {normalize_for_matching(clean_ingredient_name(item["name"])[0]): item for item in pantry_items}

    freezer_items = await freezer_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    freezer_items_map = {normalize_for_matching(clean_ingredient_name(item["name"])[0]): item for item in freezer_items}
    
    shopping_list = []
    for match_key, ingredient in needed_ingredients.items():
        availability_sources = []
        available_quantity_parts = []

        fridge_item = fridge_items_map.get(match_key)
        pantry_item = pantry_items_map.get(match_key)
        freezer_item = freezer_items_map.get(match_key)

        if fridge_item:
            availability_sources.append("fridge")
            available_quantity_parts.append(f"Fridge: {fridge_item['quantity']}")
        if pantry_item:
            availability_sources.append("pantry")
            available_quantity_parts.append(f"Pantry: {pantry_item['quantity']}")
        if freezer_item:
            availability_sources.append("freezer")
            available_quantity_parts.append(f"Freezer: {freezer_item['quantity']}")

        if availability_sources:
            ingredient["available_in"] = availability_sources
            ingredient["available_quantity"] = " ; ".join(available_quantity_parts)
            ingredient["note"] = f"Available: {ingredient['available_quantity']}"
        else:
            ingredient["available_in"] = []

        shopping_list.append(ingredient)
    
    category_order = [
        'Fresh Vegetables', 'Fresh Fruit', 'Fresh Herbs',
        'Meat & Poultry', 'Fish & Seafood',
        'Dairy & Eggs', 'Bakery',
        'Pasta, Rice & Grains', 'Canned & Jarred',
        'Oils & Condiments', 'Spices & Seasonings',
        'Baking', 'Nuts & Seeds', 'Stock & Broth', 'Other'
    ]
    
    def sort_key(item):
        cat = item.get("category", "Other")
        try:
            return category_order.index(cat)
        except ValueError:
            return len(category_order)
    
    shopping_list.sort(key=sort_key)
    
    return {"items": shopping_list}

# ==================== HEALTH CHECK ====================

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

# ==================== MANGUM HANDLER ====================

handler = Mangum(app, lifespan="off")
