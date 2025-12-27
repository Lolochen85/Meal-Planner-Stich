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
    meals: Dict[str, Dict[str, Optional[str]]]  # {"monday": {"breakfast": recipe_id, "lunch": recipe_id, "dinner": recipe_id}}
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
    """Add comprehensive pre-populated recipes including batch cooking bases"""
    existing_count = await recipes_collection.count_documents({"user_id": None})
    if existing_count == 0:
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