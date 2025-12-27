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

# Collections
users_collection = db["users"]
sessions_collection = db["user_sessions"]
fridge_items_collection = db["fridge_items"]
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

class Recipe(BaseModel):
    recipe_id: str = Field(default_factory=lambda: f"recipe_{uuid.uuid4().hex[:12]}")
    user_id: Optional[str] = None  # None for pre-populated recipes
    name: str
    description: str
    prep_time: str
    cook_time: str
    servings: int
    protein_per_serving: str = "30g+"  # Protein content per serving
    ingredients: List[Dict[str, Any]]  # [{"name": "item", "quantity": "2 cups", "category": "produce"}]
    instructions: List[str]
    cuisine: Optional[str] = None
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

# Recipe Endpoints
@app.get("/api/recipes")
async def get_recipes(request: Request):
    """Get all recipes (pre-populated + user's custom recipes)"""
    user = await authenticate_request(request)
    # Get pre-populated recipes and user's custom recipes
    recipes = await recipes_collection.find(
        {"$or": [{"user_id": None}, {"user_id": user.user_id}]},
        {"_id": 0}
    ).to_list(length=None)
    return recipes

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
async def create_meal_plan(plan: MealPlan, request: Request):
    """Create or update meal plan for a week"""
    user = await authenticate_request(request)
    plan.user_id = user.user_id
    
    # Check if plan exists for this week
    existing = await meal_plans_collection.find_one(
        {"user_id": user.user_id, "week_start_date": plan.week_start_date}
    )
    
    if existing:
        # Update existing plan
        await meal_plans_collection.update_one(
            {"user_id": user.user_id, "week_start_date": plan.week_start_date},
            {"$set": {"meals": plan.meals}}
        )
    else:
        # Create new plan
        await meal_plans_collection.insert_one(plan.dict())
    
    return plan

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
    for day_meals in meal_plan["meals"].values():
        for meal_recipe_id in day_meals.values():
            if meal_recipe_id:
                recipe_ids.add(meal_recipe_id)
    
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
    
    # Subtract fridge items from needed ingredients
    shopping_list = []
    for name, ingredient in needed_ingredients.items():
        if name in fridge_items_map:
            # Item exists in fridge - mark it but still add to list with note
            ingredient["note"] = f"Check fridge (have {fridge_items_map[name]['quantity']})"
            shopping_list.append(ingredient)
        else:
            # Need to buy this item
            shopping_list.append(ingredient)
    
    # Sort by category
    shopping_list.sort(key=lambda x: x.get("category", "Other"))
    
    return {"items": shopping_list}

# Initialize Pre-populated Recipes
@app.on_event("startup")
async def initialize_recipes():
    """Add MOB-style high-protein freezable batch cooking recipes"""
    existing_count = await recipes_collection.count_documents({"user_id": None})
    if existing_count > 0:
        return  # Recipes already initialized
    
    # Generate batch base IDs
    pulled_pork_id = f"recipe_{uuid.uuid4().hex[:12]}"
    curry_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    bolognese_id = f"recipe_{uuid.uuid4().hex[:12]}"
    
    mob_recipes = [
        # === BATCH 1: PULLED PORK (Freezable) ===
        {
            "recipe_id": pulled_pork_id,
            "user_id": None,
            "name": "🔥 BATCH: Slow Cooker Pulled Pork",
            "description": "Make once, eat 4 ways! Tender pulled pork - freeze half for later. 35g protein per portion.",
            "prep_time": "15 mins",
            "cook_time": "8 hours",
            "servings": 8,
            "protein_per_serving": "35g",
            "batch_yield": "8 portions (freeze 4, use 4 fresh)",
            "is_batch_cooking": True,
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["batch", "freezable", "high-protein", "meal-prep"],
            "image_url": "https://images.unsplash.com/photo-1648455320791-a667c8aab7e4",
            "cuisine": "American",
            "ingredients": [
                {"name": "Pork shoulder", "quantity": "2.5kg", "category": "meat"},
                {"name": "Onion", "quantity": "2 large", "category": "produce"},
                {"name": "Garlic", "quantity": "8 cloves", "category": "produce"},
                {"name": "Paprika", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Cumin", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Brown sugar", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Apple cider vinegar", "quantity": "1/2 cup", "category": "pantry"}
            ],
            "instructions": [
                "Rub pork with paprika, cumin, sugar, salt, pepper.",
                "Layer onions and garlic in slow cooker.",
                "Add pork and vinegar.",
                "Cook on low 8 hours until falling apart.",
                "Shred with forks.",
                "Divide into 8 portions - freeze 4 for later!",
                "Each portion = 1 meal for the recipes below."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Pulled Pork Tacos",
            "description": "Quick Mexican-style tacos using your pulled pork batch. 35g protein.",
            "prep_time": "5 mins",
            "cook_time": "5 mins",
            "servings": 4,
            "protein_per_serving": "35g",
            "batch_base_id": pulled_pork_id,
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["quick", "mexican", "from-batch"],
            "image_url": "https://images.unsplash.com/photo-1648437595587-e6a8b0cdf1f9",
            "cuisine": "Mexican",
            "ingredients": [
                {"name": "Pulled pork (from batch)", "quantity": "1 portion", "category": "meat"},
                {"name": "Tortillas", "quantity": "12", "category": "pantry"},
                {"name": "Red cabbage", "quantity": "1/4 head", "category": "produce"},
                {"name": "Lime", "quantity": "2", "category": "produce"},
                {"name": "Cilantro", "quantity": "1 bunch", "category": "produce"},
                {"name": "Sour cream", "quantity": "1/2 cup", "category": "dairy"}
            ],
            "instructions": [
                "Defrost pork portion if frozen (microwave 3 mins).",
                "Warm pork in pan with a splash of water.",
                "Shred cabbage finely.",
                "Warm tortillas.",
                "Build tacos: pork, cabbage, cilantro.",
                "Top with sour cream and lime juice."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Pulled Pork Rice Bowls",
            "description": "Asian-fusion bowl with your pulled pork. 35g protein.",
            "prep_time": "10 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "protein_per_serving": "35g",
            "batch_base_id": pulled_pork_id,
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["healthy", "asian", "from-batch"],
            "image_url": "https://images.unsplash.com/photo-1600289031464-74d374b64991",
            "cuisine": "Asian Fusion",
            "ingredients": [
                {"name": "Pulled pork (from batch)", "quantity": "1 portion", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Edamame", "quantity": "200g", "category": "produce"},
                {"name": "Cucumber", "quantity": "1", "category": "produce"},
                {"name": "Sesame oil", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "4 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Cook rice.",
                "Defrost and warm pork if needed.",
                "Cook edamame.",
                "Julienne cucumber.",
                "Build bowls: rice, pork with soy sauce, edamame, cucumber.",
                "Drizzle with sesame oil."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # === BATCH 2: CURRY BASE (Freezable) ===
        {
            "recipe_id": curry_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Coconut Curry Base",
            "description": "Freezable curry base - add protein later! Makes 6 portions. Vegetarian base with 12g protein (add meat for 30g+).",
            "prep_time": "15 mins",
            "cook_time": "30 mins",
            "servings": 6,
            "protein_per_serving": "12g (base only)",
            "batch_yield": "6 portions (freeze 3, use 3)",
            "is_batch_cooking": True,
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["batch", "freezable", "vegetarian", "curry"],
            "image_url": "https://images.unsplash.com/photo-1518710339019-eee82fe8d97f",
            "cuisine": "Indian",
            "ingredients": [
                {"name": "Coconut milk", "quantity": "3 cans", "category": "pantry"},
                {"name": "Onion", "quantity": "3 large", "category": "produce"},
                {"name": "Garlic", "quantity": "8 cloves", "category": "produce"},
                {"name": "Ginger", "quantity": "4 inches", "category": "produce"},
                {"name": "Curry powder", "quantity": "4 tbsp", "category": "pantry"},
                {"name": "Diced tomatoes", "quantity": "2 cans", "category": "pantry"},
                {"name": "Chickpeas", "quantity": "2 cans", "category": "pantry"}
            ],
            "instructions": [
                "Sauté onions until golden.",
                "Add garlic, ginger, curry powder.",
                "Add coconut milk, tomatoes, chickpeas.",
                "Simmer 25 mins.",
                "Cool and divide into 6 portions.",
                "Freeze 3 portions in zip bags (lay flat for easy storage).",
                "Add protein (chicken/tofu) when reheating!"
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Chicken Tikka Curry",
            "description": "Add chicken to curry base for high-protein meal. 38g protein.",
            "prep_time": "5 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "protein_per_serving": "38g",
            "batch_base_id": curry_base_id,
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["high-protein", "indian", "from-batch"],
            "image_url": "https://images.unsplash.com/photo-1707448829764-9474458021ed",
            "cuisine": "Indian",
            "ingredients": [
                {"name": "Curry base (from batch)", "quantity": "2 portions", "category": "pantry"},
                {"name": "Chicken breast", "quantity": "600g", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Naan bread", "quantity": "4 pieces", "category": "pantry"},
                {"name": "Fresh coriander", "quantity": "1 bunch", "category": "produce"}
            ],
            "instructions": [
                "Defrost curry base if frozen.",
                "Cut chicken into chunks.",
                "Cook rice.",
                "Heat curry, add chicken, simmer 18 mins.",
                "Warm naan.",
                "Serve with coriander."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # === BATCH 3: BOLOGNESE (Freezable) ===
        {
            "recipe_id": bolognese_id,
            "user_id": None,
            "name": "🔥 BATCH: Mega Bolognese",
            "description": "Classic Italian meat sauce - freeze in portions! 32g protein per portion.",
            "prep_time": "20 mins",
            "cook_time": "2 hours",
            "servings": 8,
            "protein_per_serving": "32g",
            "batch_yield": "8 portions (freeze 6, use 2)",
            "is_batch_cooking": True,
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["batch", "freezable", "italian", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1622973536968-3ead9e780960",
            "cuisine": "Italian",
            "ingredients": [
                {"name": "Ground beef", "quantity": "1.5kg", "category": "meat"},
                {"name": "Italian sausage", "quantity": "500g", "category": "meat"},
                {"name": "Canned tomatoes", "quantity": "4 cans", "category": "pantry"},
                {"name": "Onion", "quantity": "3 large", "category": "produce"},
                {"name": "Carrots", "quantity": "3", "category": "produce"},
                {"name": "Celery", "quantity": "4 stalks", "category": "produce"},
                {"name": "Tomato paste", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Red wine", "quantity": "1 cup", "category": "pantry"}
            ],
            "instructions": [
                "Brown beef and sausage in large pot.",
                "Remove meat, sauté diced onion, carrot, celery.",
                "Add tomato paste, cook 2 mins.",
                "Return meat, add tomatoes and wine.",
                "Simmer 2 hours, stirring occasionally.",
                "Cool and portion into 8 containers.",
                "Freeze 6 portions flat in zip bags."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Spaghetti Bolognese",
            "description": "Classic pasta using your bolognese batch. 32g protein.",
            "prep_time": "5 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "protein_per_serving": "32g",
            "batch_base_id": bolognese_id,
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["quick", "italian", "from-batch"],
            "image_url": "https://images.unsplash.com/photo-1600803907087-f56d462fd26b",
            "cuisine": "Italian",
            "ingredients": [
                {"name": "Bolognese (from batch)", "quantity": "1 portion", "category": "meat"},
                {"name": "Spaghetti", "quantity": "400g", "category": "pantry"},
                {"name": "Parmesan", "quantity": "100g", "category": "dairy"},
                {"name": "Fresh basil", "quantity": "1 bunch", "category": "produce"}
            ],
            "instructions": [
                "Defrost bolognese if frozen (microwave 4 mins).",
                "Cook spaghetti.",
                "Heat bolognese in pan.",
                "Toss pasta with sauce.",
                "Serve with parmesan and basil."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Bolognese Baked Ziti",
            "description": "Cheesy baked pasta using bolognese. 35g protein.",
            "prep_time": "10 mins",
            "cook_time": "30 mins",
            "servings": 4,
            "protein_per_serving": "35g",
            "batch_base_id": bolognese_id,
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["italian", "comfort-food", "from-batch"],
            "image_url": "https://images.pexels.com/photos/3184183/pexels-photo-3184183.jpeg",
            "cuisine": "Italian",
            "ingredients": [
                {"name": "Bolognese (from batch)", "quantity": "1 portion", "category": "meat"},
                {"name": "Ziti pasta", "quantity": "400g", "category": "pantry"},
                {"name": "Mozzarella", "quantity": "300g", "category": "dairy"},
                {"name": "Ricotta", "quantity": "250g", "category": "dairy"},
                {"name": "Parmesan", "quantity": "100g", "category": "dairy"}
            ],
            "instructions": [
                "Preheat oven to 190°C.",
                "Cook ziti, drain.",
                "Mix pasta with bolognese and ricotta.",
                "Transfer to baking dish.",
                "Top with mozzarella and parmesan.",
                "Bake 25 mins until bubbly and golden."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # === STANDALONE HIGH-PROTEIN RECIPES ===
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Honey Garlic Chicken Thighs",
            "description": "Sticky, sweet chicken with rice. 34g protein.",
            "prep_time": "10 mins",
            "cook_time": "25 mins",
            "servings": 4,
            "protein_per_serving": "34g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["easy", "asian", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1710508774177-7ac2f3492675",
            "cuisine": "Asian",
            "ingredients": [
                {"name": "Chicken thighs", "quantity": "8 pieces (1kg)", "category": "meat"},
                {"name": "Honey", "quantity": "1/3 cup", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Garlic", "quantity": "8 cloves", "category": "produce"},
                {"name": "Ginger", "quantity": "2 inches", "category": "produce"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"}
            ],
            "instructions": [
                "Mix honey, soy sauce, garlic, ginger.",
                "Sear chicken skin-down 5 mins.",
                "Flip, add sauce, simmer 20 mins.",
                "Cook rice.",
                "Serve chicken over rice with sauce."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Korean Beef Bibimbap",
            "description": "Rice bowl with seasoned beef and egg. 36g protein.",
            "prep_time": "15 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "protein_per_serving": "36g",
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["korean", "bowl", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1584278858536-52532423b9ea",
            "cuisine": "Korean",
            "ingredients": [
                {"name": "Ground beef", "quantity": "600g", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Eggs", "quantity": "4", "category": "dairy"},
                {"name": "Soy sauce", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Sesame oil", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Spinach", "quantity": "200g", "category": "produce"},
                {"name": "Carrots", "quantity": "2", "category": "produce"},
                {"name": "Gochujang", "quantity": "3 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Cook rice.",
                "Brown beef with garlic, add soy sauce and brown sugar.",
                "Sauté spinach and julienned carrots.",
                "Fry eggs sunny-side up.",
                "Build bowls: rice, beef, vegetables, egg.",
                "Top with gochujang and sesame oil."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Lemon Herb Salmon",
            "description": "Baked salmon with roasted vegetables. 38g protein.",
            "prep_time": "10 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "protein_per_serving": "38g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["healthy", "seafood", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1467003909585-2f8a72700288",
            "cuisine": "Mediterranean",
            "ingredients": [
                {"name": "Salmon fillets", "quantity": "4 pieces (700g)", "category": "meat"},
                {"name": "Lemon", "quantity": "3", "category": "produce"},
                {"name": "Fresh dill", "quantity": "1 bunch", "category": "produce"},
                {"name": "Asparagus", "quantity": "400g", "category": "produce"},
                {"name": "Cherry tomatoes", "quantity": "300g", "category": "produce"},
                {"name": "Olive oil", "quantity": "1/4 cup", "category": "pantry"}
            ],
            "instructions": [
                "Preheat oven to 200°C.",
                "Place salmon on baking sheet with vegetables.",
                "Drizzle with olive oil, lemon juice.",
                "Top salmon with dill and lemon slices.",
                "Bake 18-20 mins until salmon flakes.",
                "Serve immediately."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Chicken Fajita Bowls",
            "description": "Mexican bowls with seasoned chicken. 35g protein.",
            "prep_time": "15 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "protein_per_serving": "35g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["mexican", "healthy", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1668665771757-4d42737d295a",
            "cuisine": "Mexican",
            "ingredients": [
                {"name": "Chicken breast", "quantity": "700g", "category": "meat"},
                {"name": "Bell peppers", "quantity": "3", "category": "produce"},
                {"name": "Onion", "quantity": "2", "category": "produce"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Black beans", "quantity": "1 can", "category": "pantry"},
                {"name": "Fajita seasoning", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Avocado", "quantity": "2", "category": "produce"}
            ],
            "instructions": [
                "Slice chicken and toss with fajita seasoning.",
                "Cook rice and heat black beans.",
                "Sear chicken in hot pan 8-10 mins.",
                "Sauté sliced peppers and onions.",
                "Build bowls: rice, beans, chicken, vegetables.",
                "Top with sliced avocado."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Thai Basil Beef",
            "description": "Spicy Thai stir-fry with beef. 33g protein.",
            "prep_time": "10 mins",
            "cook_time": "10 mins",
            "servings": 4,
            "protein_per_serving": "33g",
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["thai", "spicy", "quick"],
            "image_url": "https://images.unsplash.com/photo-1626804475297-41608ea09aeb",
            "cuisine": "Thai",
            "ingredients": [
                {"name": "Beef sirloin", "quantity": "600g", "category": "meat"},
                {"name": "Thai basil", "quantity": "2 cups", "category": "produce"},
                {"name": "Chilies", "quantity": "4-6", "category": "produce"},
                {"name": "Garlic", "quantity": "6 cloves", "category": "produce"},
                {"name": "Fish sauce", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"}
            ],
            "instructions": [
                "Cook rice.",
                "Slice beef thinly.",
                "Heat wok until smoking hot.",
                "Stir-fry beef 2 mins, remove.",
                "Stir-fry garlic and chilies 30 seconds.",
                "Return beef, add sauces and basil.",
                "Serve immediately over rice."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Greek Chicken Souvlaki",
            "description": "Marinated chicken skewers with tzatziki. 36g protein.",
            "prep_time": "20 mins (+ 2h marinating)",
            "cook_time": "15 mins",
            "servings": 4,
            "protein_per_serving": "36g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["greek", "grilled", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1599021419847-d8a7a6aba5b4",
            "cuisine": "Greek",
            "ingredients": [
                {"name": "Chicken breast", "quantity": "800g", "category": "meat"},
                {"name": "Greek yogurt", "quantity": "1 cup", "category": "dairy"},
                {"name": "Lemon", "quantity": "3", "category": "produce"},
                {"name": "Garlic", "quantity": "6 cloves", "category": "produce"},
                {"name": "Cucumber", "quantity": "1", "category": "produce"},
                {"name": "Pita bread", "quantity": "8", "category": "pantry"},
                {"name": "Oregano", "quantity": "2 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Marinate chicken: yogurt, lemon, garlic, oregano (2 hours).",
                "Make tzatziki: yogurt, cucumber, garlic, lemon.",
                "Thread chicken onto skewers.",
                "Grill 12-15 mins, turning often.",
                "Warm pita bread.",
                "Serve with tzatziki and salad."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Teriyaki Salmon Bowl",
            "description": "Glazed salmon with rice and edamame. 40g protein.",
            "prep_time": "10 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "protein_per_serving": "40g",
            "is_freezable": False,
            "meal_type": "dinner",
            "tags": ["japanese", "healthy", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1542354255-839e272e3408",
            "cuisine": "Japanese",
            "ingredients": [
                {"name": "Salmon fillets", "quantity": "4 pieces (700g)", "category": "meat"},
                {"name": "Teriyaki sauce", "quantity": "1/2 cup", "category": "pantry"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Edamame", "quantity": "300g", "category": "produce"},
                {"name": "Sesame seeds", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Green onions", "quantity": "4", "category": "produce"}
            ],
            "instructions": [
                "Cook rice.",
                "Pan-sear salmon 3 mins per side.",
                "Add teriyaki sauce, simmer 5 mins.",
                "Cook edamame.",
                "Build bowls: rice, salmon, edamame.",
                "Top with sesame seeds and green onions."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Moroccan Meatballs",
            "description": "Spiced meatballs in tomato sauce. 34g protein.",
            "prep_time": "20 mins",
            "cook_time": "30 mins",
            "servings": 4,
            "protein_per_serving": "34g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["moroccan", "comfort-food", "freezable"],
            "image_url": "https://images.unsplash.com/photo-1591266798549-32fa7cd32f45",
            "cuisine": "Moroccan",
            "ingredients": [
                {"name": "Ground beef", "quantity": "700g", "category": "meat"},
                {"name": "Canned tomatoes", "quantity": "2 cans", "category": "pantry"},
                {"name": "Onion", "quantity": "2", "category": "produce"},
                {"name": "Cumin", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Paprika", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Cinnamon", "quantity": "1 tsp", "category": "pantry"},
                {"name": "Couscous", "quantity": "2 cups", "category": "pantry"}
            ],
            "instructions": [
                "Mix beef with half the spices, form meatballs.",
                "Brown meatballs in pan.",
                "Remove meatballs, sauté onions.",
                "Add tomatoes and remaining spices.",
                "Return meatballs, simmer 25 mins.",
                "Prepare couscous, serve with meatballs."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Jerk Chicken with Rice & Peas",
            "description": "Caribbean spiced chicken. 37g protein.",
            "prep_time": "15 mins (+ 1h marinating)",
            "cook_time": "35 mins",
            "servings": 4,
            "protein_per_serving": "37g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["caribbean", "spicy", "high-protein"],
            "image_url": "https://images.pexels.com/photos/2338407/pexels-photo-2338407.jpeg",
            "cuisine": "Caribbean",
            "ingredients": [
                {"name": "Chicken thighs", "quantity": "8 pieces (1kg)", "category": "meat"},
                {"name": "Jerk seasoning", "quantity": "4 tbsp", "category": "pantry"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Kidney beans", "quantity": "1 can", "category": "pantry"},
                {"name": "Coconut milk", "quantity": "1 cup", "category": "pantry"},
                {"name": "Scotch bonnet", "quantity": "1", "category": "produce"}
            ],
            "instructions": [
                "Marinate chicken with jerk seasoning (1 hour).",
                "Bake chicken at 200°C for 35 mins.",
                "Cook rice with coconut milk, beans, and pepper.",
                "Let rice steam 10 mins.",
                "Serve chicken with rice and peas."
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Beef Burrito Bowls",
            "description": "Mexican-style bowls with seasoned beef. 36g protein.",
            "prep_time": "15 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "protein_per_serving": "36g",
            "is_freezable": True,
            "meal_type": "dinner",
            "tags": ["mexican", "bowl", "high-protein"],
            "image_url": "https://images.unsplash.com/photo-1520066391310-428f06ebd602",
            "cuisine": "Mexican",
            "ingredients": [
                {"name": "Ground beef", "quantity": "700g", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Black beans", "quantity": "1 can", "category": "pantry"},
                {"name": "Corn", "quantity": "1 cup", "category": "produce"},
                {"name": "Lettuce", "quantity": "1 head", "category": "produce"},
                {"name": "Cheddar", "quantity": "200g", "category": "dairy"},
                {"name": "Salsa", "quantity": "1 cup", "category": "pantry"}
            ],
            "instructions": [
                "Brown beef with taco seasoning.",
                "Cook rice.",
                "Heat beans and corn.",
                "Chop lettuce and tomatoes.",
                "Build bowls with all toppings.",
                "Customize to your liking!"
            ],
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    await recipes_collection.insert_many(mob_recipes)
        pre_populated_recipes = [
            {
                "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
                "user_id": None,
                "name": "Classic Spaghetti Carbonara",
                "description": "A traditional Italian pasta dish with eggs, cheese, and bacon.",
                "prep_time": "10 mins",
                "cook_time": "20 mins",
                "servings": 4,
                "ingredients": [
                    {"name": "Spaghetti", "quantity": "400g", "category": "pantry"},
                    {"name": "Bacon", "quantity": "200g", "category": "meat"},
                    {"name": "Eggs", "quantity": "4 large", "category": "dairy"},
                    {"name": "Parmesan cheese", "quantity": "100g", "category": "dairy"},
                    {"name": "Black pepper", "quantity": "1 tsp", "category": "pantry"},
                    {"name": "Salt", "quantity": "to taste", "category": "pantry"}
                ],
                "instructions": [
                    "Bring a large pot of salted water to boil and cook spaghetti according to package directions.",
                    "While pasta cooks, cut bacon into small pieces and fry until crispy.",
                    "In a bowl, whisk together eggs, grated parmesan, and black pepper.",
                    "Reserve 1 cup of pasta water, then drain pasta.",
                    "Add hot pasta to the bacon pan, remove from heat.",
                    "Pour egg mixture over pasta and toss quickly, adding pasta water to create a creamy sauce.",
                    "Serve immediately with extra parmesan and black pepper."
                ],
                "cuisine": "Italian",
                "is_user_created": False,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
                "user_id": None,
                "name": "Chicken Stir Fry",
                "description": "Quick and healthy stir-fry with chicken and vegetables.",
                "prep_time": "15 mins",
                "cook_time": "15 mins",
                "servings": 4,
                "ingredients": [
                    {"name": "Chicken breast", "quantity": "500g", "category": "meat"},
                    {"name": "Bell peppers", "quantity": "2 large", "category": "produce"},
                    {"name": "Broccoli", "quantity": "1 head", "category": "produce"},
                    {"name": "Soy sauce", "quantity": "3 tbsp", "category": "pantry"},
                    {"name": "Garlic", "quantity": "3 cloves", "category": "produce"},
                    {"name": "Ginger", "quantity": "1 inch", "category": "produce"},
                    {"name": "Vegetable oil", "quantity": "2 tbsp", "category": "pantry"}
                ],
                "instructions": [
                    "Cut chicken into bite-sized pieces and season with salt and pepper.",
                    "Chop vegetables into uniform pieces.",
                    "Heat oil in a large wok or skillet over high heat.",
                    "Add chicken and cook until golden brown, about 5-6 minutes.",
                    "Add garlic and ginger, stir for 30 seconds.",
                    "Add vegetables and stir-fry for 3-4 minutes until tender-crisp.",
                    "Pour soy sauce over everything and toss to coat.",
                    "Serve hot with rice or noodles."
                ],
                "cuisine": "Asian",
                "is_user_created": False,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
                "user_id": None,
                "name": "Vegetable Soup",
                "description": "Hearty and nutritious vegetable soup perfect for any season.",
                "prep_time": "15 mins",
                "cook_time": "30 mins",
                "servings": 6,
                "ingredients": [
                    {"name": "Carrots", "quantity": "3 large", "category": "produce"},
                    {"name": "Celery", "quantity": "3 stalks", "category": "produce"},
                    {"name": "Onion", "quantity": "1 large", "category": "produce"},
                    {"name": "Tomatoes", "quantity": "4 medium", "category": "produce"},
                    {"name": "Vegetable broth", "quantity": "6 cups", "category": "pantry"},
                    {"name": "Green beans", "quantity": "200g", "category": "produce"},
                    {"name": "Olive oil", "quantity": "2 tbsp", "category": "pantry"}
                ],
                "instructions": [
                    "Chop all vegetables into bite-sized pieces.",
                    "Heat olive oil in a large pot over medium heat.",
                    "Sauté onion, carrots, and celery until softened, about 5 minutes.",
                    "Add chopped tomatoes and cook for 2 minutes.",
                    "Pour in vegetable broth and bring to a boil.",
                    "Add green beans and reduce heat to simmer.",
                    "Cook for 20-25 minutes until all vegetables are tender.",
                    "Season with salt and pepper to taste before serving."
                ],
                "cuisine": "International",
                "is_user_created": False,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
                "user_id": None,
                "name": "Grilled Salmon with Lemon",
                "description": "Simple and elegant grilled salmon with fresh lemon.",
                "prep_time": "10 mins",
                "cook_time": "15 mins",
                "servings": 4,
                "ingredients": [
                    {"name": "Salmon fillets", "quantity": "4 pieces", "category": "meat"},
                    {"name": "Lemon", "quantity": "2 large", "category": "produce"},
                    {"name": "Olive oil", "quantity": "3 tbsp", "category": "pantry"},
                    {"name": "Garlic", "quantity": "2 cloves", "category": "produce"},
                    {"name": "Fresh dill", "quantity": "2 tbsp", "category": "produce"},
                    {"name": "Salt", "quantity": "to taste", "category": "pantry"},
                    {"name": "Black pepper", "quantity": "to taste", "category": "pantry"}
                ],
                "instructions": [
                    "Preheat grill to medium-high heat.",
                    "Mix olive oil, lemon juice, minced garlic, and dill in a bowl.",
                    "Season salmon fillets with salt and pepper.",
                    "Brush both sides of salmon with the lemon mixture.",
                    "Place salmon on grill skin-side down.",
                    "Grill for 6-8 minutes per side until fish flakes easily.",
                    "Serve with lemon wedges and fresh dill."
                ],
                "cuisine": "Mediterranean",
                "is_user_created": False,
                "created_at": datetime.now(timezone.utc)
            },
            {
                "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
                "user_id": None,
                "name": "Beef Tacos",
                "description": "Flavorful ground beef tacos with fresh toppings.",
                "prep_time": "10 mins",
                "cook_time": "20 mins",
                "servings": 4,
                "ingredients": [
                    {"name": "Ground beef", "quantity": "500g", "category": "meat"},
                    {"name": "Taco shells", "quantity": "8 pieces", "category": "pantry"},
                    {"name": "Lettuce", "quantity": "1 head", "category": "produce"},
                    {"name": "Tomato", "quantity": "2 medium", "category": "produce"},
                    {"name": "Cheddar cheese", "quantity": "200g", "category": "dairy"},
                    {"name": "Sour cream", "quantity": "1 cup", "category": "dairy"},
                    {"name": "Taco seasoning", "quantity": "2 tbsp", "category": "pantry"},
                    {"name": "Onion", "quantity": "1 medium", "category": "produce"}
                ],
                "instructions": [
                    "Brown ground beef in a large skillet over medium-high heat.",
                    "Drain excess fat and add taco seasoning with 1/4 cup water.",
                    "Simmer for 5 minutes until sauce thickens.",
                    "Warm taco shells according to package directions.",
                    "Chop lettuce, tomatoes, and onion.",
                    "Shred cheddar cheese.",
                    "Fill taco shells with beef and desired toppings.",
                    "Serve with sour cream on top."
                ],
                "cuisine": "Mexican",
                "is_user_created": False,
                "created_at": datetime.now(timezone.utc)
            }
        ]
        await recipes_collection.insert_many(pre_populated_recipes)

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)