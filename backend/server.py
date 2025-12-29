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
pantry_items_collection = db["pantry_items"]  # NEW: Pantry collection
recipes_collection = db["recipes"]
meal_plans_collection = db["meal_plans"]

# Pydantic Models
class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime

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

async def authenticate_request(request: Request) -> User:
    """Authenticate request from cookie or Authorization header"""
    # Try cookie first
    session_token = request.cookies.get("session_token")
    
    # Fallback to Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            session_token = auth_header.replace("Bearer ", "")
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = await get_user_from_session_token(session_token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    return user

# Auth Endpoints
@app.get("/api/auth/me")
async def get_current_user(request: Request):
    """Get current user from session"""
    user = await authenticate_request(request)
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
    # New structure: meals is flat dict {day: recipe_id}
    print(f"DEBUG Shopping List: meal_plan['meals'] = {meal_plan['meals']}")
    print(f"DEBUG Shopping List: meal_plan['meals'] type = {type(meal_plan['meals'])}")
    
    for day, recipe_id in meal_plan["meals"].items():
        print(f"DEBUG: Day {day}, recipe_id = {recipe_id}, type = {type(recipe_id)}")
        if recipe_id:
            # Ensure recipe_id is a string, not a dict
            if isinstance(recipe_id, dict):
                # If it's a dict, try to extract recipe_id field
                recipe_id = recipe_id.get('recipe_id', None)
            if recipe_id and isinstance(recipe_id, str):
                recipe_ids.add(recipe_id)
    
    print(f"DEBUG: Final recipe_ids = {recipe_ids}")
    
    if not recipe_ids:
        raise HTTPException(status_code=400, detail="No recipes planned for this week")
    
    recipes = await recipes_collection.find(
        {"recipe_id": {"$in": list(recipe_ids)}},
        {"_id": 0}
    ).to_list(length=None)
    
    # Aggregate all ingredients from recipes
    needed_ingredients = {}
    for recipe in recipes:
        for ingredient in recipe.get("ingredients", []):
            name = ingredient["name"].lower()
            if name in needed_ingredients:
                # Simple aggregation (would need better quantity parsing in production)
                needed_ingredients[name]["quantity"] += f" + {ingredient['quantity']}"
            else:
                needed_ingredients[name] = {
                    "name": ingredient["name"],
                    "quantity": ingredient["quantity"],
                    "category": ingredient.get("category", "Other")
                }
    
    # Get fridge items
    fridge_items = await fridge_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    fridge_items_map = {item["name"].lower(): item for item in fridge_items}

    # Get pantry items
    pantry_items = await pantry_items_collection.find({"user_id": user.user_id}, {"_id": 0}).to_list(length=None)
    pantry_items_map = {item["name"].lower(): item for item in pantry_items}
    
    # Enrich needed ingredients with availability info from fridge and pantry
    shopping_list = []
    for name, ingredient in needed_ingredients.items():
        availability_sources = []
        available_quantity_parts = []
        enough_flag = False  # Best-effort boolean if we can compare quantities

        # Helper: try to extract a numeric amount from a quantity string (very simple)
        def parse_simple_amount(q: str):
            try:
                # Take the first token that looks like a number
                token = (q or "").split()[0]
                return float(token)
            except Exception:
                return None

        needed_amount = parse_simple_amount(ingredient.get("quantity", ""))

        fridge_item = fridge_items_map.get(name)
        pantry_item = pantry_items_map.get(name)

        if fridge_item:
            availability_sources.append("fridge")
            available_quantity_parts.append(f"Fridge: {fridge_item['quantity']}")
        if pantry_item:
            availability_sources.append("pantry")
            available_quantity_parts.append(f"Pantry: {pantry_item['quantity']}")

        # Very simple "enough" check: only when we have a clean number and a single source
        if needed_amount is not None and (fridge_item or pantry_item) and not (fridge_item and pantry_item):
            source_item = fridge_item or pantry_item
            available_amount = parse_simple_amount(source_item.get("quantity", ""))
            if available_amount is not None and available_amount >= needed_amount:
                enough_flag = True

        # Build note text for UI
        if availability_sources:
            ingredient["available_in"] = availability_sources
            ingredient["available_quantity"] = " ; ".join(available_quantity_parts)
            ingredient["enough_available"] = enough_flag

            if enough_flag:
                ingredient["note"] = f"Already available ({ingredient['available_quantity']}) — should be enough."
            else:
                ingredient["note"] = f"Some available ({ingredient['available_quantity']}) — please check if enough."
        else:
            ingredient["available_in"] = []
            ingredient["enough_available"] = False

        shopping_list.append(ingredient)
    
    # Sort by category
    shopping_list.sort(key=lambda x: x.get("category", "Other"))
    
    return {"items": shopping_list}

# Initialize Pre-populated Recipes
# (Replaced by enhanced initialize_recipes below that also calls Spoonacular)

# Spoonacular integration: fetch and cache additional recipes
async def fetch_spoonacular_recipes():
    import httpx

    if not SPOONACULAR_API_KEY:
        print("Spoonacular API key not configured; skipping import")
        return

    # Map our categories to simple keyword queries
    category_queries = {
        "Red Meat": ["beef dinner", "lamb dinner"],
        "Poultry": ["chicken dinner", "turkey dinner"],
        "Fish & Seafood": ["fish dinner", "seafood dinner"],
        "Vegetarian": ["vegetarian dinner", "meatless dinner"],
        "Pork": ["pork dinner", "bacon dinner"],
    }

    async with httpx.AsyncClient(timeout=15) as client:
        for category, queries in category_queries.items():
            collected_ids = set()
            for query in queries:
                try:
                    params = {
                        "apiKey": SPOONACULAR_API_KEY,
                        "query": query,
                        "number": 25,
                        "maxReadyTime": 90,
                        "addRecipeInformation": True,
                    }
                    resp = await client.get(
                        "https://api.spoonacular.com/recipes/complexSearch",
                        params=params,
                    )
                    resp.raise_for_status()
                    data = resp.json() or {}
                    results = data.get("results", [])

                    for r in results:
                        sid = r.get("id")
                        if not sid or sid in collected_ids:
                            continue
                        collected_ids.add(sid)

                        # Map Spoonacular fields into our recipe schema
                        extended_ings = r.get("extendedIngredients") or []
                        ingredients = []
                        for ing in extended_ings:
                            name = ing.get("name") or "ingredient"
                            amount = ing.get("amount")
                            unit = ing.get("unit") or ""
                            qty_str = None
                            try:
                                if amount is not None:
                                    # Round to 2 decimals max
                                    amt = float(amount)
                                    if amt.is_integer():
                                        qty_str = f"{int(amt)} {unit}".strip()
                                    else:
                                        qty_str = f"{amt:.2f} {unit}".strip()
                            except Exception:
                                pass
                            if not qty_str:
                                qty_str = unit or "to taste"

                            aisle = (ing.get("aisle") or "").lower()
                            if any(k in aisle for k in ["meat", "sausage", "beef", "chicken", "pork", "fish", "seafood"]):
                                cat = "meat"
                            elif any(k in aisle for k in ["produce", "fruit", "vegetable", "herb"]):
                                cat = "produce"
                            elif any(k in aisle for k in ["dairy", "cheese", "milk", "yogurt"]):
                                cat = "dairy"
                            elif any(k in aisle for k in ["spices", "seasoning", "baking", "oils", "condiments"]):
                                cat = "pantry"
                            else:
                                cat = "other"

                            ingredients.append({
                                "name": name,
                                "quantity": qty_str,
                                "category": cat,
                            })

                        # Instructions: prefer analyzedInstructions, fall back to plain text
                        steps = []
                        analyzed = r.get("analyzedInstructions") or []
                        if analyzed and isinstance(analyzed, list):
                            first = analyzed[0]
                            for s in first.get("steps", []):
                                text = s.get("step")
                                if text:
                                    steps.append(text.strip())
                        else:
                            instr_text = r.get("instructions") or ""
                            if instr_text:
                                # Split on sentences as a fallback
                                raw_parts = [p.strip() for p in instr_text.replace("\r", " ").split(".")]
                                steps = [p for p in raw_parts if p]

                        # Protein per serving (best-effort if nutrition info exists)
                        protein_per_serving = ""
                        try:
                            nutrition = r.get("nutrition") or {}
                            nutrients = nutrition.get("nutrients") or []
                            for n in nutrients:
                                if (n.get("name") or "").lower() == "protein":
                                    amount = n.get("amount")
                                    unit = n.get("unit") or "g"
                                    if amount is not None:
                                        protein_per_serving = f"{int(amount)}{unit}" if float(amount).is_integer() else f"{amount}{unit}"
                                    break
                        except Exception:
                            protein_per_serving = ""

                        doc = {
                            "recipe_id": f"spoon_{sid}",
                            "user_id": None,
                            "name": r.get("title", "Untitled"),
                            "description": r.get("summary", ""),
                            "prep_time": f"{r.get('readyInMinutes', 0)} mins",
                            "cook_time": "",
                            "servings": r.get("servings", 2),
                            "servings_notes": "Imported from Spoonacular",
                            "protein_per_serving": protein_per_serving,
                            "ingredients": ingredients,
                            "instructions": steps,
                            "cuisine": (r.get("cuisines") or [None])[0],
                            "category": category,
                            "is_user_created": False,
                            "is_batch_cooking": False,
                            "batch_base_id": None,
                            "batch_yield": None,
                            "is_freezable": False,
                            "tags": ["spoonacular"],
                            "image_url": r.get("image", "https://images.unsplash.com/photo-1546069901-ba9599a7e63c"),
                            "meal_type": "dinner",
                            "created_at": datetime.now(timezone.utc),
                            "spoonacular_id": sid,
                        }

                        # Upsert by spoonacular_id to avoid duplicates
                        await recipes_collection.update_one(
                            {"spoonacular_id": sid},
                            {"$set": doc},
                            upsert=True,
                        )

                    print(f"Imported {len(collected_ids)} recipes for category {category}")
                except Exception as e:
                    print(f"Error importing recipes for category {category} / query '{query}': {e}")


@app.on_event("startup")
async def initialize_recipes():
    """Add MOB-style and Spoonacular recipes on startup"""
    existing_count = await recipes_collection.count_documents({"user_id": None})

    if existing_count == 0:
        from comprehensive_recipes import get_comprehensive_recipes
        mob_recipes = get_comprehensive_recipes()
        if mob_recipes:
            await recipes_collection.insert_many(mob_recipes)
            print(f"✅ Initialized {len(mob_recipes)} base recipes")
    else:
        print(f"Recipes already initialized: {existing_count} existing")

    # Always try to top up from Spoonacular to reach richer selection
    try:
        await fetch_spoonacular_recipes()
    except Exception as e:
        print(f"Error during Spoonacular import: {e}")

        print(f"✅ Initialized {len(mob_recipes)} recipes")

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)