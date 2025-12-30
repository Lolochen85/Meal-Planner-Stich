from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone, timedelta
import os
from dotenv import load_dotenv
import uuid
from emergentintegrations.llm.chat import LlmChat, UserMessage

load_dotenv()

app = FastAPI()

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MongoDB Connection
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY")

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

# SPOONACULAR_API_KEY removed – Spoonacular integration disabled

# Collections
users_collection = db["users"]
sessions_collection = db["user_sessions"]
fridge_items_collection = db["fridge_items"]
pantry_items_collection = db["pantry_items"]
freezer_items_collection = db["freezer_items"]
recipes_collection = db["recipes"]
meal_plans_collection = db["meal_plans"]

# Pydantic Models
class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SessionData(BaseModel):
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime

class FridgeItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"item_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None  # Optional for input, set by backend
    name: str
    quantity: str
    category: Optional[str] = "Other"
    expiry_date: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PantryItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"pantry_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None  # Optional for input, set by backend
    name: str
    quantity: str
    category: Optional[str] = "Pantry"
    best_before_date: Optional[str] = None  # Best before date
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FreezerItem(BaseModel):
    item_id: str = Field(default_factory=lambda: f"freezer_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None
    name: str
    quantity: str
    category: Optional[str] = "Frozen"
    frozen_date: Optional[str] = None  # Date item was frozen
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Recipe(BaseModel):
    recipe_id: str = Field(default_factory=lambda: f"recipe_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None  # None for pre-populated recipes
    name: str
    batch_group: Optional[str] = None  # e.g. "Batch A", "Batch B" for grouping batch sets
    description: str
    prep_time: str
    cook_time: str
    servings: int
    servings_notes: str = "Standard adult portions"  # For serving size notes
    protein_per_serving: str = "30g+"  # Protein content per serving
    ingredients: List[Dict[str, Any]]  # [{"name": "item", "quantity": "2 cups", "category": "produce"}]
    instructions: List[str]
    cuisine: Optional[str] = None
    category: str = "Other"  # Main category: Red Meat, Poultry, Fish & Seafood, Vegetarian, Pork & Lamb
    is_user_created: bool = False
    is_batch_cooking: bool = False  # True if this is a batch cooking base
    batch_base_id: Optional[str] = None  # Links to the base recipe if this is a derivative
    batch_yield: Optional[str] = None  # How much the batch makes (e.g., "6 portions")
    is_freezable: bool = False  # True if recipe can be frozen
    tags: List[str] = []  # Tags like "vegetarian", "quick", "batch-cooking", etc.
    image_url: str = "https://images.unsplash.com/photo-1546069901-ba9599a7e63c"  # Default food image
    meal_type: str = "dinner"  # breakfast, lunch, or dinner
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class MealPlan(BaseModel):
    plan_id: str = Field(default_factory=lambda: f"plan_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None  # Optional for input, set by backend
    week_start_date: str  # YYYY-MM-DD
    meals: Dict[str, Optional[str]]  # {"monday": recipe_id, "tuesday": recipe_id, ...} - only dinners
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ShoppingList(BaseModel):
    items: List[Dict[str, Any]]  # [{"name": "item", "quantity": "qty", "category": "cat"}]

# Helper Functions
async def get_user_from_session_token(session_token: str) -> Optional[User]:
    """Get user from session token (from cookie or header)"""
    session_doc = await sessions_collection.find_one({"session_token": session_token}, {"_id": 0})
    if not session_doc:
        return None
    
    # Check expiry
    expires_at = session_doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        return None
    
    user_doc = await users_collection.find_one({"user_id": session_doc["user_id"]}, {"_id": 0})
    if not user_doc:
        return None
    
    return User(**user_doc)

# Default user for non-authenticated access
DEFAULT_USER = User(
    user_id="default_user",
    email="user@mealplanner.local",
    name="Meal Planner User"
)

async def get_default_user() -> User:
    """Return the default user - no authentication required"""
    # Ensure default user exists in database
    existing = await users_collection.find_one({"user_id": DEFAULT_USER.user_id})
    if not existing:
        await users_collection.insert_one(DEFAULT_USER.dict())
    return DEFAULT_USER

async def authenticate_request(request: Request) -> User:
    """Return default user - authentication disabled"""
    return await get_default_user()

# Auth Endpoints (kept for compatibility but return default user)
@app.get("/api/auth/me")
async def get_current_user(request: Request):
    """Get current user - returns default user"""
    user = await get_default_user()
    return user.dict()

@app.post("/api/auth/session")
async def create_session(request: Request, response: Response):
    """Exchange session_id for session_token and create/update user"""
    session_id = request.headers.get("X-Session-ID")
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing X-Session-ID header")
    
    # Call Emergent Auth API
    import httpx
    async with httpx.AsyncClient() as client:
        auth_response = await client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id}
        )
        if auth_response.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid session_id")
        
        auth_data = auth_response.json()
    
    # Create or update user
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    existing_user = await users_collection.find_one({"email": auth_data["email"]}, {"_id": 0})
    
    if existing_user:
        user_id = existing_user["user_id"]
        # Update user info
        await users_collection.update_one(
            {"user_id": user_id},
            {"$set": {
                "name": auth_data["name"],
                "picture": auth_data.get("picture", "")
            }}
        )
    else:
        # Create new user
        new_user = {
            "user_id": user_id,
            "email": auth_data["email"],
            "name": auth_data["name"],
            "picture": auth_data.get("picture", ""),
            "created_at": datetime.now(timezone.utc)
        }
        await users_collection.insert_one(new_user)
    
    # Create session
    session_token = auth_data["session_token"]
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session_data = {
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at,
        "created_at": datetime.now(timezone.utc)
    }
    await sessions_collection.insert_one(session_data)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7*24*60*60
    )
    
    # Return user data
    user_doc = await users_collection.find_one({"user_id": user_id}, {"_id": 0})
    return user_doc

@app.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    """Logout user and clear session"""
    session_token = request.cookies.get("session_token")
    if session_token:
        await sessions_collection.delete_one({"session_token": session_token})
    
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out successfully"}

# Fridge Items Endpoints
@app.get("/api/fridge-items")
async def get_fridge_items(request: Request):
    """Get all fridge items for current user"""
    user = await authenticate_request(request)
    items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/fridge-items")
async def create_fridge_item(item: FridgeItem, request: Request):
    """Add new fridge item"""
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await fridge_items_collection.insert_one(item.dict())
    return item

@app.put("/api/fridge-items/{item_id}")
async def update_fridge_item(item_id: str, item: FridgeItem, request: Request):
    """Update fridge item"""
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
    """Delete fridge item"""
    user = await authenticate_request(request)
    result = await fridge_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# Pantry Items Endpoints
@app.get("/api/pantry-items")
async def get_pantry_items(request: Request):
    """Get all pantry items for current user"""
    user = await authenticate_request(request)
    items = await pantry_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/pantry-items")
async def create_pantry_item(item: PantryItem, request: Request):
    """Add new pantry item"""
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await pantry_items_collection.insert_one(item.dict())
    return item

@app.put("/api/pantry-items/{item_id}")
async def update_pantry_item(item_id: str, item: PantryItem, request: Request):
    """Update pantry item"""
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
    """Delete pantry item"""
    user = await authenticate_request(request)
    result = await pantry_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# Freezer Endpoints
@app.get("/api/freezer-items")
async def get_freezer_items(request: Request):
    """Get all freezer items for authenticated user"""
    user = await authenticate_request(request)
    items = await freezer_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    return items

@app.post("/api/freezer-items")
async def create_freezer_item(item: FreezerItem, request: Request):
    """Add new freezer item"""
    user = await authenticate_request(request)
    item.user_id = user.user_id
    await freezer_items_collection.insert_one(item.dict())
    return item

@app.put("/api/freezer-items/{item_id}")
async def update_freezer_item(item_id: str, item: FreezerItem, request: Request):
    """Update freezer item"""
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
    """Delete freezer item"""
    user = await authenticate_request(request)
    result = await freezer_items_collection.delete_one({"item_id": item_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Item deleted successfully"}

# Favorites collection
favorites_collection = db["favorites"]


# Recipe Endpoints
@app.get("/api/recipes")
async def get_recipes(request: Request, category: Optional[str] = None):
    """Get all recipes (pre-populated + user's custom recipes), optionally filtered by category"""
    user = await authenticate_request(request)
    # Get pre-populated recipes and user's custom recipes
    query = {"$or": [{"user_id": None}, {"user_id": user.user_id}]}
    if category:
        query["category"] = category
    
    recipes = await recipes_collection.find(query, {"_id": 0}).to_list(length=None)
    return recipes

@app.get("/api/recipes/categories")
async def get_recipe_categories(request: Request):
    """Get all available recipe categories"""
    await authenticate_request(request)
    categories = await recipes_collection.distinct("category", {"user_id": None})
    return {"categories": categories}

@app.post("/api/recipes")
async def create_recipe(recipe: Recipe, request: Request):
    """Create custom recipe"""
    user = await authenticate_request(request)
    recipe.user_id = user.user_id
    recipe.is_user_created = True
    await recipes_collection.insert_one(recipe.dict())
    return recipe

@app.get("/api/recipes/{recipe_id}")
async def get_recipe(recipe_id: str, request: Request):
    """Get specific recipe"""
    user = await authenticate_request(request)
    recipe = await recipes_collection.find_one({"recipe_id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe

@app.delete("/api/recipes/{recipe_id}")
async def delete_recipe(recipe_id: str, request: Request):
    """Delete user's custom recipe"""
    user = await authenticate_request(request)

# Favorites Endpoints
@app.get("/api/favorites")
async def get_favorites(request: Request):
    """Get all favorite recipes for the current user"""
    user = await authenticate_request(request)
    favs = await favorites_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    recipe_ids = [f["recipe_id"] for f in favs]
    if not recipe_ids:
        return []
    recipes = await recipes_collection.find({"recipe_id": {"$in": recipe_ids}}, {"_id": 0}).to_list(length=None)
    return recipes


@app.post("/api/favorites")
async def add_favorite(body: Dict[str, str], request: Request):
    """Add a recipe to favorites"""
    user = await authenticate_request(request)
    recipe_id = body.get("recipe_id")
    if not recipe_id:
        raise HTTPException(status_code=400, detail="recipe_id is required")

    # Ensure recipe exists
    recipe = await recipes_collection.find_one({"recipe_id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")

    await favorites_collection.update_one(
        {"user_id": user.user_id, "recipe_id": recipe_id},
        {"$set": {"user_id": user.user_id, "recipe_id": recipe_id}},
        upsert=True,
    )
    return {"message": "Added to favorites"}


@app.delete("/api/favorites/{recipe_id}")
async def remove_favorite(recipe_id: str, request: Request):
    """Remove recipe from favorites"""
    user = await authenticate_request(request)
    result = await favorites_collection.delete_one({"user_id": user.user_id, "recipe_id": recipe_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Favorite not found")
    return {"message": "Removed from favorites"}

    result = await recipes_collection.delete_one({"recipe_id": recipe_id, "user_id": user.user_id, "is_user_created": True})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Recipe not found or not deletable")
    return {"message": "Recipe deleted successfully"}

# AI Recipe Suggestions Endpoint
@app.post("/api/recipes/ai-suggestions")
async def get_ai_recipe_suggestions(request: Request):
    """Get AI-powered recipe suggestions based on fridge items"""
    user = await authenticate_request(request)
    
    # Get fridge items
    fridge_items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    
    if not fridge_items:
        raise HTTPException(status_code=400, detail="No fridge items found. Add items to get suggestions.")
    
    # Format fridge items for AI
    items_text = ", ".join([f"{item['name']} ({item['quantity']})" for item in fridge_items])
    
    # Create LLM chat instance
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"recipe_suggest_{user.user_id}_{datetime.now().timestamp()}",
        system_message="You are a creative chef assistant. Suggest 3 delicious recipes based on available ingredients. Format each recipe as JSON with fields: name, description, prep_time, cook_time, servings, ingredients (array of objects with name, quantity, category), instructions (array of steps), and cuisine."
    ).with_model("openai", "gpt-5.2")
    
    # Generate suggestions
    prompt = f"""Based on these ingredients in my fridge: {items_text}

Suggest 3 creative recipes I can make. For each recipe, provide:
- name
- description (1-2 sentences)
- prep_time (e.g., "15 mins")
- cook_time (e.g., "30 mins")
- servings (number)
- ingredients (list of objects with name, quantity, category like produce/dairy/meat/pantry/other)
- instructions (list of numbered steps)
- cuisine (type)

Respond ONLY with valid JSON array format: [{...}, {...}, {...}]"""
    
    user_message = UserMessage(text=prompt)
    response = await chat.send_message(user_message)
    
    # Parse AI response
    import json
    try:
        # Extract JSON from response
        response_text = response.strip()
        if response_text.startswith("```json"):
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif response_text.startswith("```"):
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        suggestions = json.loads(response_text)
        return {"suggestions": suggestions}
    except Exception as e:
        # Fallback: return raw response
        return {"suggestions": [], "raw_response": response, "error": str(e)}

# Meal Plan Endpoints
@app.get("/api/meal-plans")
async def get_meal_plans(request: Request, week_start_date: Optional[str] = None):
    """Get meal plans for user (optionally for specific week)"""
    user = await authenticate_request(request)
    query = {"user_id": user.user_id}
    if week_start_date:
        query["week_start_date"] = week_start_date
    
    plans = await meal_plans_collection.find(query, {"_id": 0}).to_list(length=None)
    return plans

@app.post("/api/meal-plans")
async def create_meal_plan(request: Request):
    """Create or update meal plan for a week"""
    user = await authenticate_request(request)
    
    # Get raw JSON to debug
    try:
        body = await request.json()
        print(f"DEBUG: Received meal plan data: {body}")
        print(f"DEBUG: Meals type: {type(body.get('meals'))}")
        print(f"DEBUG: Meals content: {body.get('meals')}")
        
        # Manually create MealPlan object
        plan = MealPlan(
            week_start_date=body['week_start_date'],
            meals=body['meals'],
            user_id=user.user_id
        )
        
        print(f"DEBUG: Created plan object: {plan}")
        
    except Exception as e:
        print(f"DEBUG: Error parsing meal plan: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid meal plan data: {str(e)}")
    
    # Check if plan exists for this week
    existing = await meal_plans_collection.find_one(
        {"user_id": user.user_id, "week_start_date": plan.week_start_date},
        {"_id": 0}
    )
    
    if existing:
        # Update existing plan
        result = await meal_plans_collection.update_one(
            {"user_id": user.user_id, "week_start_date": plan.week_start_date},
            {"$set": {"meals": plan.meals}}
        )
        return {"message": "Meal plan updated successfully", "plan": plan.dict()}
    else:
        # Create new plan
        await meal_plans_collection.insert_one(plan.dict())
        return {"message": "Meal plan created successfully", "plan": plan.dict()}


@app.delete("/api/meal-plans/{plan_id}")
async def delete_meal_plan(plan_id: str, request: Request):
    """Delete meal plan"""
    user = await authenticate_request(request)
    result = await meal_plans_collection.delete_one({"plan_id": plan_id, "user_id": user.user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Meal plan not found")
    return {"message": "Meal plan deleted successfully"}

# Shopping List Generation
@app.post("/api/shopping-list/generate")
async def generate_shopping_list(request: Request, body: Dict[str, str]):
    """Generate shopping list based on meal plan and fridge inventory"""
    user = await authenticate_request(request)
    week_start_date = body.get("week_start_date")
    
    if not week_start_date:
        raise HTTPException(status_code=400, detail="week_start_date is required")
    
    # Get meal plan for the week
    meal_plan = await meal_plans_collection.find_one(
        {"user_id": user.user_id, "week_start_date": week_start_date},
        {"_id": 0}
    )
    
    if not meal_plan:
        raise HTTPException(status_code=404, detail="No meal plan found for this week")
    
    # Get all recipes for the week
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
    
    # ====== IMPROVED QUANTITY PARSING & AGGREGATION ======
    import re
    from fractions import Fraction
    
    def clean_ingredient_name(name: str) -> tuple:
        """
        Clean ingredient name by removing preparation instructions.
        Returns (clean_name, display_name)
        """
        original = name
        name = name.lower().strip()
        
        # Common abbreviations -> full names
        abbreviations = {
            'avo': 'avocado',
            'veg': 'vegetable',
            'choc': 'chocolate',
            'tom': 'tomato',
            'parm': 'parmesan',
            'mozz': 'mozzarella',
            'cuke': 'cucumber',
            'zuke': 'courgette',
            'spud': 'potato',
            'cauli': 'cauliflower',
            'broc': 'broccoli',
        }
        for abbr, full in abbreviations.items():
            if name == abbr or name.startswith(abbr + ' ') or name.startswith(abbr + ','):
                name = name.replace(abbr, full, 1)
        
        # Remove preparation instructions (everything after comma or certain phrases)
        # e.g., "avocado, stoned and sliced" -> "avocado"
        prep_separators = [', ', ' - ', ' – ']
        for sep in prep_separators:
            if sep in name:
                name = name.split(sep)[0]
        
        # Remove preparation words/phrases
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
        
        # Remove content in parentheses (often prep instructions or alternatives)
        name = re.sub(r'\([^)]*\)', '', name)
        
        # Remove articles (a, an, the)
        name = re.sub(r'\b(a|an|the)\b', '', name, flags=re.IGNORECASE)
        
        # Remove "of" phrases like "bunch of", "handful of"
        name = re.sub(r'\bof\b', '', name)
        
        # Clean up extra spaces and punctuation
        name = re.sub(r'[,;]+$', '', name)  # Remove trailing punctuation
        name = ' '.join(name.split())
        
        # Create display name (capitalize first letter)
        display_name = name.capitalize() if name else original.capitalize()
        
        return (name, display_name)
    
    def normalize_for_matching(name: str) -> str:
        """Further normalize name for matching similar ingredients"""
        name = name.lower().strip()
        
        # Singularize common plurals
        if name.endswith('oes'):  # tomatoes -> tomato
            name = name[:-2]
        elif name.endswith('ies'):  # berries -> berry
            name = name[:-3] + 'y'
        elif name.endswith('ves'):  # halves -> half
            name = name[:-3] + 'f'
        elif name.endswith('s') and not name.endswith('ss'):
            name = name[:-1]
        
        # Common ingredient synonyms
        synonyms = {
            'spring onion': 'green onion',
            'scallion': 'green onion',
            'coriander': 'cilantro',
            'courgette': 'zucchini',
            'aubergine': 'eggplant',
            'capsicum': 'bell pepper',
            'rocket': 'arugula',
            'prawns': 'shrimp',
            'mince': 'ground meat',
            'minced beef': 'ground beef',
            'minced pork': 'ground pork',
            'minced lamb': 'ground lamb',
            'double cream': 'heavy cream',
            'single cream': 'light cream',
            'caster sugar': 'superfine sugar',
            'icing sugar': 'powdered sugar',
            'plain flour': 'all-purpose flour',
            'self-raising flour': 'self-rising flour',
            'bicarbonate of soda': 'baking soda',
        }
        for syn, standard in synonyms.items():
            if syn in name:
                name = name.replace(syn, standard)
        
        return name
    
    def categorize_for_shopping(name: str) -> str:
        """Categorize ingredient for shopping list sections"""
        name_lower = name.lower()
        
        # Fresh Produce - Fruits & Vegetables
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
        
        # Meat & Poultry
        meat = ['chicken', 'beef', 'pork', 'lamb', 'turkey', 'duck', 'bacon', 
                'ham', 'sausage', 'mince', 'steak', 'fillet', 'breast', 'thigh',
                'wing', 'drumstick', 'chorizo', 'prosciutto', 'pancetta', 'salami']
        if any(m in name_lower for m in meat):
            return 'Meat & Poultry'
        
        # Fish & Seafood
        fish = ['fish', 'salmon', 'tuna', 'cod', 'prawn', 'shrimp', 'mussel',
                'crab', 'lobster', 'mackerel', 'sardine', 'anchov', 'haddock',
                'tilapia', 'sea bass', 'trout', 'halibut', 'scallop', 'squid']
        if any(f in name_lower for f in fish):
            return 'Fish & Seafood'
        
        # Dairy & Eggs
        dairy = ['milk', 'cream', 'cheese', 'yogurt', 'yoghurt', 'butter', 'egg',
                 'creme fraiche', 'mascarpone', 'ricotta', 'mozzarella', 'parmesan',
                 'cheddar', 'feta', 'halloumi', 'brie', 'goat cheese']
        if any(d in name_lower for d in dairy):
            return 'Dairy & Eggs'
        
        # Bakery
        bakery = ['bread', 'roll', 'baguette', 'ciabatta', 'tortilla', 'wrap',
                  'pitta', 'pita', 'naan', 'flatbread', 'croissant', 'brioche']
        if any(b in name_lower for b in bakery):
            return 'Bakery'
        
        # Pasta, Rice & Grains
        grains = ['pasta', 'spaghetti', 'penne', 'fusilli', 'tagliatelle', 'linguine',
                  'lasagne', 'noodle', 'rice', 'risotto', 'quinoa', 'couscous',
                  'bulgur', 'barley', 'oat', 'polenta', 'orzo', 'gnocchi']
        if any(g in name_lower for g in grains):
            return 'Pasta, Rice & Grains'
        
        # Canned & Jarred
        canned = ['tinned', 'canned', 'can of', 'tin of', 'passata', 'chopped tomato',
                  'coconut milk', 'chickpea', 'kidney bean', 'black bean', 'lentil']
        if any(c in name_lower for c in canned):
            return 'Canned & Jarred'
        
        # Oils, Sauces & Condiments
        condiments = ['oil', 'olive oil', 'vegetable oil', 'vinegar', 'soy sauce',
                      'worcestershire', 'fish sauce', 'oyster sauce', 'ketchup',
                      'mayonnaise', 'mustard', 'honey', 'maple syrup', 'tahini',
                      'harissa', 'pesto', 'miso', 'sriracha', 'hot sauce']
        if any(c in name_lower for c in condiments):
            return 'Oils & Condiments'
        
        # Spices & Seasonings
        spices = ['salt', 'pepper', 'cumin', 'paprika', 'turmeric', 'cinnamon',
                  'nutmeg', 'cardamom', 'garam masala', 'curry', 'chilli powder',
                  'cayenne', 'mixed spice', 'five spice', 'oregano dried']
        if any(s in name_lower for s in spices):
            return 'Spices & Seasonings'
        
        # Baking
        baking = ['flour', 'sugar', 'baking powder', 'baking soda', 'bicarbonate',
                  'yeast', 'vanilla', 'cocoa', 'chocolate']
        if any(b in name_lower for b in baking):
            return 'Baking'
        
        # Nuts & Seeds
        nuts = ['almond', 'walnut', 'cashew', 'pistachio', 'pecan', 'hazelnut',
                'peanut', 'pine nut', 'sesame', 'sunflower seed', 'pumpkin seed']
        if any(n in name_lower for n in nuts):
            return 'Nuts & Seeds'
        
        # Stock & Broth
        if 'stock' in name_lower or 'broth' in name_lower or 'bouillon' in name_lower:
            return 'Stock & Broth'
        
        return 'Other'
    
    def parse_quantity(qty_str: str) -> tuple:
        """
        Parse a quantity string into (amount, unit).
        Returns (float_amount, unit_string) or (None, original_string) if unparseable.
        """
        if not qty_str:
            return (None, '')
        
        qty_str = qty_str.strip()
        
        # Handle unicode fractions
        fraction_map = {'½': 0.5, '¼': 0.25, '¾': 0.75, '⅓': 0.333, '⅔': 0.667, '⅛': 0.125}
        for frac, val in fraction_map.items():
            if frac in qty_str:
                # Check if there's a whole number before the fraction
                match = re.match(rf'^(\d+)\s*{frac}', qty_str)
                if match:
                    whole = float(match.group(1))
                    qty_str = qty_str.replace(match.group(0), str(whole + val))
                else:
                    qty_str = qty_str.replace(frac, str(val))
        
        # Pattern: number (with optional fraction) followed by optional unit
        pattern = r'^([\d./]+(?:\s*[\d./]+)?)\s*(.*)$'
        match = re.match(pattern, qty_str)
        
        if match:
            num_str = match.group(1).strip()
            unit = match.group(2).strip().lower()
            
            try:
                # Handle fractions like "1/2"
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
            except:
                return (None, qty_str)
        
        return (None, qty_str)
    
    def normalize_unit(unit: str) -> tuple:
        """
        Normalize units to a standard form. Returns (normalized_unit, multiplier).
        The multiplier converts the unit to the base unit.
        """
        unit = unit.lower().strip()
        
        # Weight units -> grams
        weight_map = {
            'kg': ('g', 1000), 'kilogram': ('g', 1000), 'kilograms': ('g', 1000),
            'g': ('g', 1), 'gram': ('g', 1), 'grams': ('g', 1),
            'oz': ('g', 28.35), 'ounce': ('g', 28.35), 'ounces': ('g', 28.35),
            'lb': ('g', 453.6), 'lbs': ('g', 453.6), 'pound': ('g', 453.6), 'pounds': ('g', 453.6),
        }
        
        # Volume units -> ml
        volume_map = {
            'l': ('ml', 1000), 'litre': ('ml', 1000), 'litres': ('ml', 1000), 
            'liter': ('ml', 1000), 'liters': ('ml', 1000),
            'ml': ('ml', 1), 'millilitre': ('ml', 1), 'millilitres': ('ml', 1),
            'tbsp': ('tbsp', 1), 'tablespoon': ('tbsp', 1), 'tablespoons': ('tbsp', 1),
            'tsp': ('tsp', 1), 'teaspoon': ('tsp', 1), 'teaspoons': ('tsp', 1),
            'cup': ('cup', 1), 'cups': ('cup', 1),
        }
        
        # Count units (keep as-is but normalize plural)
        count_map = {
            'tin': ('tin', 1), 'tins': ('tin', 1), 'can': ('tin', 1), 'cans': ('tin', 1),
            'pack': ('pack', 1), 'packs': ('pack', 1), 'packet': ('pack', 1), 'packets': ('pack', 1),
            'bunch': ('bunch', 1), 'bunches': ('bunch', 1),
            'clove': ('clove', 1), 'cloves': ('clove', 1),
            'slice': ('slice', 1), 'slices': ('slice', 1),
            'piece': ('piece', 1), 'pieces': ('piece', 1),
            'sprig': ('sprig', 1), 'sprigs': ('sprig', 1),
            'handful': ('handful', 1), 'handfuls': ('handful', 1),
            'rasher': ('rasher', 1), 'rashers': ('rasher', 1),
            'fillet': ('fillet', 1), 'fillets': ('fillet', 1),
            'breast': ('breast', 1), 'breasts': ('breast', 1),
            'thigh': ('thigh', 1), 'thighs': ('thigh', 1),
            'stalk': ('stalk', 1), 'stalks': ('stalk', 1),
            'head': ('head', 1), 'heads': ('head', 1),
            'stick': ('stick', 1), 'sticks': ('stick', 1),
        }
        
        # Check each map
        for unit_map in [weight_map, volume_map, count_map]:
            if unit in unit_map:
                return unit_map[unit]
        
        # Unknown unit, return as-is
        return (unit, 1)
    
    def format_quantity(amount: float, unit: str) -> str:
        """Format a quantity nicely for display"""
        if amount is None:
            return unit if unit else "to taste"
        
        # Convert back from base units for display
        if unit == 'g' and amount >= 1000:
            amount = amount / 1000
            unit = 'kg'
        elif unit == 'ml' and amount >= 1000:
            amount = amount / 1000
            unit = 'L'
        
        # Format the number nicely
        if amount == int(amount):
            amount_str = str(int(amount))
        elif amount < 1:
            # Try to show as fraction for small amounts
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
            # Check for .5 endings
            if abs(amount - int(amount) - 0.5) < 0.01:
                amount_str = f"{int(amount)}½"
            else:
                amount_str = f"{amount:.1f}" if amount != int(amount) else str(int(amount))
        
        if unit:
            return f"{amount_str} {unit}"
        else:
            return amount_str
    
    # Aggregate ingredients with proper quantity combining
    aggregated = {}  # key: match_key, value: {display_name, quantities: {unit: amount}, category}
    
    for recipe in recipes:
        for ingredient in recipe.get("ingredients", []):
            orig_name = ingredient.get("name", "").strip()
            qty_str = ingredient.get("quantity", "")
            
            # Clean the ingredient name (remove prep instructions)
            clean_name, display_name = clean_ingredient_name(orig_name)
            
            # Normalize for matching (handle plurals, synonyms)
            match_key = normalize_for_matching(clean_name)
            
            # Get better category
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
                # Convert to base unit and add
                base_amount = amount * multiplier
                if norm_unit in aggregated[match_key]["quantities"]:
                    aggregated[match_key]["quantities"][norm_unit] += base_amount
                else:
                    aggregated[match_key]["quantities"][norm_unit] = base_amount
            else:
                # Couldn't parse, keep original for display
                if qty_str and qty_str not in aggregated[match_key]["unparseable"]:
                    aggregated[match_key]["unparseable"].append(qty_str)
    
    # Build final shopping list
    needed_ingredients = {}
    for match_key, data in aggregated.items():
        # Format the combined quantity
        qty_parts = []
        for unit, amount in data["quantities"].items():
            qty_parts.append(format_quantity(amount, unit))
        
        # Add unparseable quantities
        for unparsed in data["unparseable"]:
            if unparsed and unparsed not in qty_parts:
                qty_parts.append(unparsed)
        
        combined_qty = " + ".join(qty_parts) if qty_parts else "some"
        
        needed_ingredients[match_key] = {
            "name": data["display_name"],
            "quantity": combined_qty,
            "category": data["category"]
        }
    
    # Get fridge items
    fridge_items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    fridge_items_map = {}
    for item in fridge_items:
        clean_name, _ = clean_ingredient_name(item["name"])
        match_key = normalize_for_matching(clean_name)
        fridge_items_map[match_key] = item

    # Get pantry items
    pantry_items = await pantry_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    pantry_items_map = {}
    for item in pantry_items:
        clean_name, _ = clean_ingredient_name(item["name"])
        match_key = normalize_for_matching(clean_name)
        pantry_items_map[match_key] = item

    # Get freezer items
    freezer_items = await freezer_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    freezer_items_map = {}
    for item in freezer_items:
        clean_name, _ = clean_ingredient_name(item["name"])
        match_key = normalize_for_matching(clean_name)
        freezer_items_map[match_key] = item
    
    # Enrich needed ingredients with availability info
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
    
    # Sort by category in logical shopping order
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

# Initialize Pre-populated Recipes

def categorize_recipe_from_json(recipe_data: dict) -> str:
    """Auto-categorize a recipe based on subcategory, dish type, and ingredients"""
    
    # Get metadata
    subcategory = (recipe_data.get('subcategory') or '').lower()
    dish_type = (recipe_data.get('dish_type') or '').lower()
    name = (recipe_data.get('name') or '').lower()
    
    # Get all ingredients as lowercase text
    ingredients_raw = recipe_data.get('ingredients', [])
    if isinstance(ingredients_raw, list):
        ingredients_text = ' '.join([str(i).lower() for i in ingredients_raw])
    else:
        ingredients_text = str(ingredients_raw).lower()
    
    combined_text = f"{subcategory} {dish_type} {name} {ingredients_text}"
    
    # === CATEGORY DETECTION (ordered by priority) ===
    
    # 1. BREAKFAST - check before desserts since "muffins" can be savoury
    if 'breakfast' in subcategory or 'breakfast' in dish_type or 'brunch' in subcategory:
        return "Breakfast & Brunch"
    breakfast_keywords = ['pancake', 'waffle', 'omelette', 'omelet', 'scrambled egg', 
                          'porridge', 'granola', 'smoothie bowl', 'french toast', 
                          'eggs benedict', 'shakshuka']
    # Only match if it's clearly breakfast (check name only, not ingredients)
    if any(kw in name for kw in breakfast_keywords):
        return "Breakfast & Brunch"
    
    # 2. DESSERTS - be more specific to avoid savoury items
    if 'dessert' in subcategory or 'dessert' in dish_type:
        return "Desserts & Sweet"
    # Sweet dessert keywords - check name only, be very specific
    dessert_keywords = ['brownie', 'cookie', 'biscuit', 'pudding', 'ice cream', 'sorbet', 
                        'mousse', 'cheesecake', 'trifle', 'meringue', 'pavlova', 'fudge', 
                        'truffle', 'cupcake', 'tiramisu', 'panna cotta', 'crème brûlée', 
                        'creme brulee', 'sundae', 'parfait', 'sticky toffee']
    if any(kw in name for kw in dessert_keywords):
        # But exclude savoury mousses/puddings
        if 'mousse' in name and any(x in name for x in ['salmon', 'fish', 'chicken', 'ham']):
            pass  # Not a dessert
        elif 'pudding' in name and any(x in name for x in ['yorkshire', 'black', 'steak']):
            pass  # Not a dessert
        else:
            return "Desserts & Sweet"
    # Cakes - but not rice cakes, fish cakes, crab cakes etc
    if 'cake' in name and not any(x in name for x in ['rice cake', 'fish cake', 'crab cake', 'potato cake', 'bubble', 'pancake']):
        return "Desserts & Sweet"
    # Soufflés - only sweet ones
    if 'soufflé' in name or 'souffle' in name:
        if any(sweet in name for sweet in ['chocolate', 'raspberry', 'lemon', 'orange', 'vanilla', 'strawberry']):
            return "Desserts & Sweet"
        # Otherwise it's probably savoury (cheese soufflé etc)
    # Sweet pies and tarts specifically
    sweet_indicators = ['apple', 'berry', 'cherry', 'peach', 'pecan', 'pumpkin pie', 
                        'lemon', 'key lime', 'chocolate', 'fruit', 'apricot', 
                        'raspberry', 'strawberry', 'blueberry', 'vanilla',
                        'custard', 'almond', 'pear', 'plum', 'rhubarb', 'mango', 
                        'banoffee', 'treacle', 'pecan']
    # Exclude savoury tarts/pies with cheese, onion, meat
    savoury_indicators = ['cheese', 'onion', 'ham', 'bacon', 'chicken', 'beef', 'pork', 
                          'goat', 'mushroom', 'spinach', 'tomato', 'vegetable', 'quiche',
                          'shepherd', 'cottage', 'fish', 'meat', 'potato', 'leek']
    if ('pie' in name or 'tart' in name or 'crumble' in name):
        if any(sweet in name for sweet in sweet_indicators) and not any(sav in name for sav in savoury_indicators):
            return "Desserts & Sweet"
    
    # 3. FISH & SEAFOOD
    if 'fish' in subcategory or 'seafood' in subcategory:
        return "Fish & Seafood"
    fish_keywords = ['fish', 'salmon', 'tuna', 'cod', 'prawns', 'prawn', 'shrimp', 'seafood', 
                     'mussel', 'crab', 'lobster', 'mackerel', 'sardine', 'anchov', 'haddock', 
                     'tilapia', 'sea bass', 'trout', 'halibut', 'scallop', 'squid', 'calamari', 
                     'clam', 'oyster', 'monkfish', 'plaice', 'sole', 'bream', 'seabass']
    if any(kw in combined_text for kw in fish_keywords):
        return "Fish & Seafood"
    
    # 4. POULTRY (Chicken, Turkey, Duck)
    if 'chicken' in subcategory:
        return "Chicken & Poultry"
    poultry_keywords = ['chicken', 'turkey', 'duck', 'poultry', 'hen', 'guinea fowl']
    if any(kw in combined_text for kw in poultry_keywords):
        return "Chicken & Poultry"
    
    # 5. BEEF
    beef_keywords = ['beef', 'steak', 'sirloin', 'ribeye', 'brisket', 'oxtail', 'veal']
    if any(kw in combined_text for kw in beef_keywords):
        return "Beef"
    
    # 6. LAMB
    lamb_keywords = ['lamb', 'mutton']
    if any(kw in combined_text for kw in lamb_keywords):
        return "Lamb"
    
    # 7. PORK
    pork_keywords = ['pork', 'bacon', 'ham', 'sausage', 'chorizo', 'prosciutto', 
                     'pancetta', 'gammon', 'salami', 'pepperoni']
    if any(kw in combined_text for kw in pork_keywords):
        return "Pork"
    
    # 8. PASTA & NOODLES
    if 'pasta' in subcategory:
        return "Pasta & Noodles"
    pasta_keywords = ['spaghetti', 'penne', 'fusilli', 'tagliatelle', 'linguine', 'lasagne', 
                      'lasagna', 'macaroni', 'ravioli', 'gnocchi', 'noodle', 'ramen', 
                      'udon', 'pad thai', 'chow mein', 'lo mein', 'carbonara', 'bolognese',
                      'pappardelle', 'rigatoni', 'orzo', 'fettuccine']
    if any(kw in name for kw in pasta_keywords):
        return "Pasta & Noodles"
    
    # 9. SALADS
    if 'salad' in name and 'fruit salad' not in name:
        return "Salads"
    
    # 10. SOUPS & STEWS
    soup_keywords = ['soup', 'stew', 'chowder', 'broth', 'bisque', 'goulash', 'casserole', 'hotpot']
    if any(kw in name for kw in soup_keywords):
        return "Soups & Stews"
    
    # 11. VEGAN (explicit)
    if 'vegan' in subcategory or 'vegan' in dish_type:
        return "Vegan"
    
    # 12. VEGETARIAN - Check if no meat detected
    meat_indicators = ['chicken', 'beef', 'pork', 'lamb', 'turkey', 'duck', 'fish', 'salmon',
                       'prawn', 'shrimp', 'bacon', 'ham', 'sausage', 'meat', 'mince', 'steak',
                       'chorizo', 'pancetta', 'anchov', 'tuna', 'cod', 'haddock', 'crab',
                       'lobster', 'mussel', 'squid', 'pepperoni', 'salami', 'gammon']
    
    if not any(kw in combined_text for kw in meat_indicators):
        # Further categorize vegetarian dishes
        if 'vegetarian' in subcategory:
            return "Vegetarian"
        if 'cheese' in subcategory or 'cheese' in name:
            return "Vegetarian"
        # Default vegetarian
        return "Vegetarian"
    
    # 13. Check explicit meat category
    if 'meat' in subcategory:
        return "Beef"
    
    return "Other"

def map_json_recipe_to_schema(recipe_data: dict) -> dict:
    """Map a recipe from recipes.json to our Recipe schema"""
    
    # Parse times
    times = recipe_data.get('times', {})
    prep_time = times.get('Preparation', 'N/A')
    cook_time = times.get('Cooking', 'N/A')
    if cook_time == 'No Time':
        cook_time = '0 mins'
    
    # Parse servings
    serves = recipe_data.get('serves', 2)
    if isinstance(serves, str):
        try:
            serves = int(serves.split()[0])
        except:
            serves = 2
    
    # Parse protein from nutrients
    nutrients = recipe_data.get('nutrients', {})
    protein = nutrients.get('protein', 'N/A')
    
    # Parse ingredients - convert string list to structured format with proper quantity extraction
    ingredients_raw = recipe_data.get('ingredients', [])
    ingredients = []
    
    import re
    
    def parse_ingredient_string(ing_str: str) -> tuple:
        """Parse ingredient string like '2 tbsp olive oil' into (quantity, name)"""
        ing_str = ing_str.strip()
        
        # Units that should be matched as complete words
        units = r'(?:tbsp|tsp|tablespoons?|teaspoons?|cups?|ml|litres?|liters?|g|kg|oz|lbs?|pounds?|packs?|bunch(?:es)?|handfuls?|pinch(?:es)?|slices?|pieces?|cloves?|sprigs?|cans?|tins?|jars?|bottles?|sheets?|rashers?|fillets?|breasts?|thighs?|stalks?|heads?|sticks?|large|medium|small|whole)'
        
        # Pattern 1: Number + unit (e.g., "2 tbsp", "100g", "½ pack")
        # The unit must be followed by a space or end of the quantity portion
        pattern_with_unit = rf'^([\d½¼¾⅓⅔⅛/\-\s]+(?:x\s+)?{units})\s+'
        match = re.match(pattern_with_unit, ing_str, re.IGNORECASE)
        if match:
            quantity = match.group(1).strip()
            name = ing_str[match.end():].strip()
            if quantity and name:
                return quantity, name
        
        # Pattern 2: Number + size descriptor + noun (e.g., "1 large onion", "2 small carrots")
        size_pattern = r'^([\d½¼¾⅓⅔⅛/\-]+\s+(?:large|medium|small|whole))\s+'
        match = re.match(size_pattern, ing_str, re.IGNORECASE)
        if match:
            quantity = match.group(1).strip()
            name = ing_str[match.end():].strip()
            if quantity and name:
                return quantity, name
        
        # Pattern 3: Just a number/fraction at the start (e.g., "2 eggs", "½ cucumber")
        # Must be followed by a space and then a letter (not another number)
        simple_pattern = r'^([\d½¼¾⅓⅔⅛/\-]+)\s+(?=[a-zA-Z])'
        match = re.match(simple_pattern, ing_str)
        if match:
            quantity = match.group(1).strip()
            name = ing_str[match.end():].strip()
            if quantity and name:
                return quantity, name
        
        # No quantity found, return full string as name
        return "", ing_str
    
    def categorize_ingredient(ing_str: str) -> str:
        """Categorize ingredient based on keywords"""
        ing_lower = ing_str.lower()
        
        # Meat & Poultry
        if any(kw in ing_lower for kw in ['chicken', 'beef', 'pork', 'lamb', 'turkey', 'duck', 
                                           'bacon', 'ham', 'sausage', 'mince', 'steak', 'fillet',
                                           'breast', 'thigh', 'wing', 'drumstick', 'chorizo',
                                           'prosciutto', 'pancetta', 'salami']):
            return 'Meat & Poultry'
        
        # Fish & Seafood
        if any(kw in ing_lower for kw in ['fish', 'salmon', 'tuna', 'cod', 'prawn', 'shrimp',
                                           'mussel', 'crab', 'lobster', 'mackerel', 'sardine',
                                           'anchov', 'haddock', 'tilapia', 'sea bass', 'trout',
                                           'halibut', 'scallop', 'squid', 'calamari', 'clam',
                                           'oyster', 'seafood', 'smoked salmon']):
            return 'Fish & Seafood'
        
        # Dairy & Eggs
        if any(kw in ing_lower for kw in ['milk', 'cream', 'cheese', 'yogurt', 'yoghurt', 
                                           'butter', 'egg', 'creme fraiche', 'mascarpone',
                                           'ricotta', 'mozzarella', 'parmesan', 'cheddar',
                                           'feta', 'halloumi', 'brie', 'camembert', 'goat',
                                           'soured cream', 'double cream', 'single cream']):
            return 'Dairy & Eggs'
        
        # Fresh Produce - Vegetables
        if any(kw in ing_lower for kw in ['tomato', 'onion', 'garlic', 'pepper', 'carrot',
                                           'lettuce', 'spinach', 'potato', 'mushroom', 
                                           'cucumber', 'celery', 'broccoli', 'cabbage',
                                           'courgette', 'zucchini', 'aubergine', 'eggplant',
                                           'leek', 'spring onion', 'shallot', 'beetroot',
                                           'asparagus', 'corn', 'sweetcorn', 'pea', 'bean',
                                           'kale', 'chard', 'rocket', 'watercress', 'radish',
                                           'turnip', 'parsnip', 'swede', 'squash', 'pumpkin',
                                           'cauliflower', 'fennel', 'artichoke', 'chilli',
                                           'ginger', 'butternut', 'sweet potato']):
            return 'Fresh Produce'
        
        # Fresh Produce - Fruits
        if any(kw in ing_lower for kw in ['lemon', 'lime', 'orange', 'apple', 'banana',
                                           'avocado', 'mango', 'pineapple', 'strawberr',
                                           'blueberr', 'raspberr', 'blackberr', 'grape',
                                           'melon', 'watermelon', 'peach', 'plum', 'pear',
                                           'cherry', 'fig', 'pomegranate', 'passion fruit',
                                           'kiwi', 'papaya', 'coconut', 'berries']):
            return 'Fresh Produce'
        
        # Fresh Herbs
        if any(kw in ing_lower for kw in ['basil', 'parsley', 'cilantro', 'coriander', 'mint',
                                           'dill', 'chive', 'thyme', 'rosemary', 'sage',
                                           'oregano', 'tarragon', 'bay leaf', 'bay leaves',
                                           'fresh herb']):
            return 'Fresh Herbs'
        
        # Bakery & Bread
        if any(kw in ing_lower for kw in ['bread', 'roll', 'baguette', 'ciabatta', 'tortilla',
                                           'wrap', 'pitta', 'pita', 'naan', 'flatbread',
                                           'croissant', 'brioche', 'sourdough', 'focaccia',
                                           'breadcrumb', 'crouton', 'toast']):
            return 'Bakery'
        
        # Pasta, Rice & Grains
        if any(kw in ing_lower for kw in ['pasta', 'spaghetti', 'penne', 'fusilli', 'tagliatelle',
                                           'linguine', 'fettuccine', 'macaroni', 'lasagne',
                                           'noodle', 'rice', 'risotto', 'arborio', 'basmati',
                                           'quinoa', 'couscous', 'bulgur', 'barley', 'oat',
                                           'polenta', 'orzo', 'gnocchi', 'pappardelle']):
            return 'Pasta, Rice & Grains'
        
        # Canned & Jarred
        if any(kw in ing_lower for kw in ['can ', 'canned', 'tinned', 'tin ', 'jar ', 'jarred',
                                           'chopped tomato', 'passata', 'tomato puree',
                                           'coconut milk', 'chickpea', 'kidney bean',
                                           'black bean', 'cannellini', 'borlotti', 'lentil']):
            return 'Canned & Jarred'
        
        # Oils, Vinegars & Condiments
        if any(kw in ing_lower for kw in ['oil', 'olive oil', 'vegetable oil', 'sunflower',
                                           'vinegar', 'balsamic', 'wine vinegar', 'soy sauce',
                                           'worcestershire', 'fish sauce', 'oyster sauce',
                                           'sriracha', 'tabasco', 'ketchup', 'mayonnaise',
                                           'mustard', 'honey', 'maple syrup', 'tahini',
                                           'harissa', 'pesto', 'miso']):
            return 'Oils & Condiments'
        
        # Spices & Seasonings
        if any(kw in ing_lower for kw in ['salt', 'pepper', 'cumin', 'coriander seed', 'paprika',
                                           'turmeric', 'cinnamon', 'nutmeg', 'clove', 'cardamom',
                                           'garam masala', 'curry', 'chilli powder', 'cayenne',
                                           'oregano dried', 'dried herb', 'mixed spice',
                                           'five spice', 'sumac', 'za\'atar', 'seasoning']):
            return 'Spices & Seasonings'
        
        # Baking
        if any(kw in ing_lower for kw in ['flour', 'sugar', 'baking powder', 'baking soda',
                                           'bicarbonate', 'yeast', 'vanilla', 'cocoa',
                                           'chocolate', 'icing', 'fondant', 'marzipan']):
            return 'Baking'
        
        # Nuts & Seeds
        if any(kw in ing_lower for kw in ['almond', 'walnut', 'cashew', 'pistachio', 'pecan',
                                           'hazelnut', 'peanut', 'pine nut', 'macadamia',
                                           'sesame', 'sunflower seed', 'pumpkin seed',
                                           'chia', 'flax', 'nut']):
            return 'Nuts & Seeds'
        
        # Stock & Broth
        if any(kw in ing_lower for kw in ['stock', 'broth', 'bouillon', 'stock cube',
                                           'chicken stock', 'beef stock', 'vegetable stock']):
            return 'Stock & Broth'
        
        # Wine & Alcohol
        if any(kw in ing_lower for kw in ['wine', 'beer', 'brandy', 'sherry', 'marsala',
                                           'vermouth', 'rum', 'whisky', 'vodka', 'liqueur']):
            return 'Wine & Cooking Alcohol'
        
        # Default
        return 'Other'
    
    for ing in ingredients_raw:
        if isinstance(ing, str):
            quantity, name = parse_ingredient_string(ing)
            category = categorize_ingredient(ing)
            
            ingredients.append({
                "name": name if name else ing,
                "quantity": quantity if quantity else "to taste",
                "category": category
            })
        else:
            ingredients.append(ing)
    
    # Build tags
    tags = []
    difficulty = recipe_data.get('difficult', 'Easy')
    if difficulty == 'Easy':
        tags.append('easy')
    subcategory = recipe_data.get('subcategory', '')
    if 'vegan' in subcategory.lower():
        tags.append('vegan')
    if 'vegetarian' in subcategory.lower():
        tags.append('vegetarian')
    
    # Determine meal type from subcategory/dish_type
    subcategory_lower = (subcategory or '').lower()
    dish_type_lower = (recipe_data.get('dish_type') or '').lower()
    if 'breakfast' in subcategory_lower or 'breakfast' in dish_type_lower:
        meal_type = 'breakfast'
    elif 'lunch' in subcategory_lower or 'lunch' in dish_type_lower:
        meal_type = 'lunch'
    elif 'dessert' in subcategory_lower or 'dessert' in dish_type_lower:
        meal_type = 'dessert'
    else:
        meal_type = 'dinner'
    
    return {
        "recipe_id": f"json_{recipe_data.get('id', uuid.uuid4().hex[:12])}",
        "user_id": None,  # Pre-populated recipe
        "name": recipe_data.get('name', 'Unknown Recipe'),
        "description": recipe_data.get('description', ''),
        "prep_time": prep_time,
        "cook_time": cook_time,
        "servings": serves,
        "servings_notes": f"Serves {serves}",
        "protein_per_serving": protein,
        "category": categorize_recipe_from_json(recipe_data),
        "ingredients": ingredients,
        "instructions": recipe_data.get('steps', []),
        "cuisine": None,
        "is_user_created": False,
        "is_batch_cooking": False,
        "batch_base_id": None,
        "batch_group": None,
        "batch_yield": None,
        "is_freezable": False,
        "tags": tags,
        "image_url": recipe_data.get('image', 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c'),
        "meal_type": meal_type,
        "source_url": recipe_data.get('url'),  # Keep source URL for reference
        "author": recipe_data.get('author'),
        "difficulty": difficulty,
        "nutrients": nutrients,
        "created_at": datetime.now(timezone.utc)
    }

async def import_recipes_from_json():
    """Import recipes from the user-provided recipes.json file"""
    import json
    import os
    
    json_path = "/app/artifacts/recipes.json"
    
    if not os.path.exists(json_path):
        print(f"⚠️ recipes.json not found at {json_path}")
        return 0
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            recipes_data = json.load(f)
        
        if not isinstance(recipes_data, list):
            print("⚠️ recipes.json should contain a list of recipes")
            return 0
        
        imported_count = 0
        skipped_count = 0
        
        for recipe_data in recipes_data:
            try:
                mapped_recipe = map_json_recipe_to_schema(recipe_data)
                
                # Upsert: update if exists, insert if not
                result = await recipes_collection.update_one(
                    {"recipe_id": mapped_recipe["recipe_id"]},
                    {"$set": mapped_recipe},
                    upsert=True
                )
                
                if result.upserted_id:
                    imported_count += 1
                else:
                    skipped_count += 1
                    
            except Exception as e:
                print(f"⚠️ Error importing recipe '{recipe_data.get('name', 'unknown')}': {e}")
                continue
        
        print(f"✅ JSON Import: {imported_count} new recipes imported, {skipped_count} already existed")
        return imported_count
        
    except Exception as e:
        print(f"❌ Error reading recipes.json: {e}")
        return 0

@app.on_event("startup")
async def initialize_recipes():
    """Import recipes from recipes.json on startup"""
    
    # Import from recipes.json (with upsert to avoid duplicates)
    json_imported = await import_recipes_from_json()
    
    # Final count
    total_count = await recipes_collection.count_documents({"user_id": None})
    print(f"📊 Total recipes available: {total_count}")

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)