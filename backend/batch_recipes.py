"""
Comprehensive recipe database with batch cooking bases
Inspired by MOB Kitchen's batch cooking approach
"""
from datetime import datetime, timezone
import uuid

def get_all_recipes():
    """Returns a comprehensive list of recipes including batch cooking bases and derivatives"""
    
    # Batch Cooking Base IDs (generated once)
    pulled_pork_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    roasted_veg_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    curry_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    tomato_sauce_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    rice_beans_base_id = f"recipe_{uuid.uuid4().hex[:12]}"
    
    recipes = [
        # ==================== BATCH COOKING BASE 1: PULLED PORK ====================
        {
            "recipe_id": pulled_pork_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Slow Cooker Pulled Pork Base",
            "description": "Make once, eat 4 ways! This tender pulled pork is your base for tacos, sandwiches, bowls, and more throughout the week.",
            "prep_time": "15 mins",
            "cook_time": "8 hours",
            "servings": 8,
            "batch_yield": "8 portions (use for 4 different meals)",
            "is_batch_cooking": True,
            "tags": ["batch-cooking", "meal-prep", "protein"],
            "ingredients": [
                {"name": "Pork shoulder", "quantity": "2kg", "category": "meat"},
                {"name": "Onion", "quantity": "2 large", "category": "produce"},
                {"name": "Garlic", "quantity": "6 cloves", "category": "produce"},
                {"name": "Paprika", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Cumin", "quantity": "1 tbsp", "category": "pantry"},
                {"name": "Brown sugar", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Apple cider vinegar", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Chicken broth", "quantity": "1 cup", "category": "pantry"}
            ],
            "instructions": [
                "Rub pork with paprika, cumin, brown sugar, salt, and pepper.",
                "Place sliced onions and garlic in slow cooker bottom.",
                "Place pork on top.",
                "Add vinegar and broth.",
                "Cook on low for 8 hours until tender.",
                "Shred with two forks and mix with cooking juices.",
                "Divide into 4 portions for different meals throughout the week."
            ],
            "cuisine": "American",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Pulled Pork Tacos",
            "description": "Use your pulled pork base for delicious Mexican-style tacos.",
            "prep_time": "5 mins",
            "cook_time": "5 mins",
            "servings": 4,
            "batch_base_id": pulled_pork_base_id,
            "tags": ["quick", "from-batch"],
            "ingredients": [
                {"name": "Pulled pork base", "quantity": "2 portions", "category": "meat"},
                {"name": "Tortillas", "quantity": "8 pieces", "category": "pantry"},
                {"name": "Lime", "quantity": "2", "category": "produce"},
                {"name": "Cilantro", "quantity": "1 bunch", "category": "produce"},
                {"name": "Red cabbage", "quantity": "1/4 head", "category": "produce"},
                {"name": "Sour cream", "quantity": "1/2 cup", "category": "dairy"}
            ],
            "instructions": [
                "Warm pulled pork in a pan.",
                "Warm tortillas.",
                "Shred cabbage finely.",
                "Assemble tacos with pork, cabbage, cilantro.",
                "Squeeze lime and add sour cream."
            ],
            "cuisine": "Mexican",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Pulled Pork Rice Bowl",
            "description": "Asian-inspired bowl using your pulled pork base.",
            "prep_time": "10 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "batch_base_id": pulled_pork_base_id,
            "tags": ["healthy", "from-batch"],
            "ingredients": [
                {"name": "Pulled pork base", "quantity": "2 portions", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Edamame", "quantity": "1 cup", "category": "produce"},
                {"name": "Cucumber", "quantity": "1", "category": "produce"},
                {"name": "Carrots", "quantity": "2", "category": "produce"},
                {"name": "Sesame oil", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "3 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Cook rice according to package directions.",
                "Mix pulled pork with soy sauce and sesame oil.",
                "Julienne cucumber and carrots.",
                "Cook edamame.",
                "Assemble bowls with rice, pork, and vegetables.",
                "Drizzle with extra sesame oil."
            ],
            "cuisine": "Asian Fusion",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # ==================== BATCH COOKING BASE 2: ROASTED VEGETABLES ====================
        {
            "recipe_id": roasted_veg_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Mediterranean Roasted Vegetable Base",
            "description": "Roast once, eat all week! Perfect for pasta, grain bowls, wraps, and more.",
            "prep_time": "20 mins",
            "cook_time": "45 mins",
            "servings": 8,
            "batch_yield": "8 portions (use for 4 different meals)",
            "is_batch_cooking": True,
            "tags": ["batch-cooking", "vegetarian", "meal-prep"],
            "ingredients": [
                {"name": "Eggplant", "quantity": "2 large", "category": "produce"},
                {"name": "Zucchini", "quantity": "3", "category": "produce"},
                {"name": "Bell peppers", "quantity": "4", "category": "produce"},
                {"name": "Red onion", "quantity": "3", "category": "produce"},
                {"name": "Cherry tomatoes", "quantity": "500g", "category": "produce"},
                {"name": "Garlic", "quantity": "8 cloves", "category": "produce"},
                {"name": "Olive oil", "quantity": "1/2 cup", "category": "pantry"},
                {"name": "Dried oregano", "quantity": "2 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Preheat oven to 220°C (425°F).",
                "Chop all vegetables into similar-sized pieces.",
                "Toss with olive oil, oregano, salt, and pepper.",
                "Spread on large baking sheets in single layer.",
                "Roast for 45 minutes, stirring halfway.",
                "Let cool and divide into 4 portions.",
                "Store in airtight containers for up to 5 days."
            ],
            "cuisine": "Mediterranean",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Roasted Veg Pasta",
            "description": "Quick pasta using your roasted vegetable base.",
            "prep_time": "5 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "batch_base_id": roasted_veg_base_id,
            "tags": ["quick", "vegetarian", "from-batch"],
            "ingredients": [
                {"name": "Roasted vegetable base", "quantity": "2 portions", "category": "produce"},
                {"name": "Pasta", "quantity": "400g", "category": "pantry"},
                {"name": "Feta cheese", "quantity": "200g", "category": "dairy"},
                {"name": "Fresh basil", "quantity": "1 bunch", "category": "produce"},
                {"name": "Pine nuts", "quantity": "1/4 cup", "category": "pantry"}
            ],
            "instructions": [
                "Cook pasta according to package directions.",
                "Warm roasted vegetables in a large pan.",
                "Drain pasta, reserving 1 cup pasta water.",
                "Toss pasta with vegetables and pasta water.",
                "Top with crumbled feta, basil, and pine nuts."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Mediterranean Wraps",
            "description": "Easy lunch wraps using roasted vegetables.",
            "prep_time": "5 mins",
            "cook_time": "0 mins",
            "servings": 4,
            "batch_base_id": roasted_veg_base_id,
            "tags": ["quick", "vegetarian", "lunch", "from-batch"],
            "ingredients": [
                {"name": "Roasted vegetable base", "quantity": "2 portions", "category": "produce"},
                {"name": "Large tortillas", "quantity": "4", "category": "pantry"},
                {"name": "Hummus", "quantity": "1 cup", "category": "pantry"},
                {"name": "Mixed greens", "quantity": "2 cups", "category": "produce"},
                {"name": "Feta cheese", "quantity": "100g", "category": "dairy"}
            ],
            "instructions": [
                "Spread hummus on each tortilla.",
                "Add roasted vegetables (can be cold or warm).",
                "Top with mixed greens and crumbled feta.",
                "Roll up tightly and cut in half.",
                "Perfect for packed lunches!"
            ],
            "cuisine": "Mediterranean",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # ==================== BATCH COOKING BASE 3: CURRY BASE ====================
        {
            "recipe_id": curry_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Coconut Curry Base",
            "description": "One curry base, multiple meals! Add different proteins or keep it veggie.",
            "prep_time": "15 mins",
            "cook_time": "30 mins",
            "servings": 8,
            "batch_yield": "8 portions (use for 3-4 different meals)",
            "is_batch_cooking": True,
            "tags": ["batch-cooking", "vegetarian", "freezer-friendly"],
            "ingredients": [
                {"name": "Coconut milk", "quantity": "4 cans", "category": "pantry"},
                {"name": "Onion", "quantity": "3 large", "category": "produce"},
                {"name": "Garlic", "quantity": "8 cloves", "category": "produce"},
                {"name": "Ginger", "quantity": "3 inches", "category": "produce"},
                {"name": "Curry powder", "quantity": "4 tbsp", "category": "pantry"},
                {"name": "Turmeric", "quantity": "1 tbsp", "category": "pantry"},
                {"name": "Diced tomatoes", "quantity": "2 cans", "category": "pantry"},
                {"name": "Vegetable oil", "quantity": "3 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Sauté diced onions in oil until golden.",
                "Add minced garlic and ginger, cook 2 minutes.",
                "Stir in curry powder and turmeric.",
                "Add coconut milk and tomatoes.",
                "Simmer for 20 minutes.",
                "Divide into portions and freeze what you won't use this week."
            ],
            "cuisine": "Indian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Chickpea Curry",
            "description": "Add chickpeas to your curry base for a protein-packed meal.",
            "prep_time": "5 mins",
            "cook_time": "10 mins",
            "servings": 4,
            "batch_base_id": curry_base_id,
            "tags": ["vegetarian", "quick", "from-batch"],
            "ingredients": [
                {"name": "Curry base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Chickpeas", "quantity": "2 cans", "category": "pantry"},
                {"name": "Spinach", "quantity": "200g", "category": "produce"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Fresh coriander", "quantity": "1 bunch", "category": "produce"}
            ],
            "instructions": [
                "Cook rice.",
                "Heat curry base in a pan.",
                "Add drained chickpeas and simmer 5 minutes.",
                "Stir in spinach until wilted.",
                "Serve over rice with fresh coriander."
            ],
            "cuisine": "Indian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Chicken Curry",
            "description": "Transform your curry base with tender chicken.",
            "prep_time": "5 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "batch_base_id": curry_base_id,
            "tags": ["protein", "quick", "from-batch"],
            "ingredients": [
                {"name": "Curry base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Chicken breast", "quantity": "500g", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Naan bread", "quantity": "4 pieces", "category": "pantry"}
            ],
            "instructions": [
                "Cut chicken into bite-sized pieces.",
                "Cook rice.",
                "Heat curry base and add chicken.",
                "Simmer 15-20 minutes until chicken is cooked.",
                "Warm naan bread.",
                "Serve curry with rice and naan."
            ],
            "cuisine": "Indian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # ==================== BATCH COOKING BASE 4: TOMATO SAUCE ====================
        {
            "recipe_id": tomato_sauce_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Italian Tomato Sauce Base",
            "description": "Classic tomato sauce base for pasta, pizza, lasagna, and more!",
            "prep_time": "15 mins",
            "cook_time": "1 hour",
            "servings": 10,
            "batch_yield": "10 portions (use for 5 different meals)",
            "is_batch_cooking": True,
            "tags": ["batch-cooking", "vegetarian", "freezer-friendly", "italian"],
            "ingredients": [
                {"name": "Canned tomatoes", "quantity": "6 cans (400g each)", "category": "pantry"},
                {"name": "Onion", "quantity": "3 large", "category": "produce"},
                {"name": "Garlic", "quantity": "12 cloves", "category": "produce"},
                {"name": "Carrots", "quantity": "3", "category": "produce"},
                {"name": "Celery", "quantity": "3 stalks", "category": "produce"},
                {"name": "Tomato paste", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Olive oil", "quantity": "1/2 cup", "category": "pantry"},
                {"name": "Dried basil", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Dried oregano", "quantity": "2 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Finely chop onion, garlic, carrots, and celery.",
                "Heat olive oil in large pot.",
                "Sauté vegetables until soft, about 10 minutes.",
                "Add tomato paste and cook 2 minutes.",
                "Add canned tomatoes, basil, oregano, salt, pepper.",
                "Simmer uncovered for 45-60 minutes, stirring occasionally.",
                "Blend if you prefer smooth sauce (optional).",
                "Cool and divide into portions."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Spaghetti Bolognese",
            "description": "Add ground beef to your tomato sauce for classic Bolognese.",
            "prep_time": "5 mins",
            "cook_time": "25 mins",
            "servings": 4,
            "batch_base_id": tomato_sauce_base_id,
            "tags": ["quick", "italian", "from-batch"],
            "ingredients": [
                {"name": "Tomato sauce base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Ground beef", "quantity": "500g", "category": "meat"},
                {"name": "Spaghetti", "quantity": "400g", "category": "pantry"},
                {"name": "Parmesan cheese", "quantity": "100g", "category": "dairy"},
                {"name": "Fresh basil", "quantity": "1 bunch", "category": "produce"}
            ],
            "instructions": [
                "Brown ground beef in a large pan.",
                "Add tomato sauce base and simmer 20 minutes.",
                "Cook spaghetti according to package directions.",
                "Drain pasta and toss with sauce.",
                "Serve with grated parmesan and fresh basil."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Margherita Pizza",
            "description": "Use your tomato sauce as pizza base!",
            "prep_time": "15 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "batch_base_id": tomato_sauce_base_id,
            "tags": ["italian", "vegetarian", "from-batch"],
            "ingredients": [
                {"name": "Tomato sauce base", "quantity": "1 portion", "category": "pantry"},
                {"name": "Pizza dough", "quantity": "2 balls", "category": "pantry"},
                {"name": "Mozzarella", "quantity": "400g", "category": "dairy"},
                {"name": "Fresh basil", "quantity": "1 bunch", "category": "produce"},
                {"name": "Olive oil", "quantity": "2 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Preheat oven to 240°C (475°F).",
                "Roll out pizza dough.",
                "Spread tomato sauce on dough.",
                "Top with torn mozzarella.",
                "Bake 12-15 minutes until golden and bubbly.",
                "Top with fresh basil and drizzle olive oil."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Shakshuka",
            "description": "Middle Eastern eggs poached in your tomato sauce.",
            "prep_time": "5 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "batch_base_id": tomato_sauce_base_id,
            "tags": ["breakfast", "vegetarian", "from-batch"],
            "ingredients": [
                {"name": "Tomato sauce base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Eggs", "quantity": "8", "category": "dairy"},
                {"name": "Feta cheese", "quantity": "100g", "category": "dairy"},
                {"name": "Fresh parsley", "quantity": "1 bunch", "category": "produce"},
                {"name": "Crusty bread", "quantity": "1 loaf", "category": "pantry"}
            ],
            "instructions": [
                "Heat tomato sauce in a large skillet.",
                "Make 8 wells in the sauce.",
                "Crack an egg into each well.",
                "Cover and cook 8-10 minutes until eggs are set.",
                "Crumble feta on top.",
                "Garnish with parsley and serve with crusty bread."
            ],
            "cuisine": "Middle Eastern",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # ==================== BATCH COOKING BASE 5: RICE & BEANS ====================
        {
            "recipe_id": rice_beans_base_id,
            "user_id": None,
            "name": "🔥 BATCH: Mexican Rice & Beans Base",
            "description": "Budget-friendly base for burritos, bowls, nachos, and more!",
            "prep_time": "10 mins",
            "cook_time": "30 mins",
            "servings": 8,
            "batch_yield": "8 portions (use for 4 different meals)",
            "is_batch_cooking": True,
            "tags": ["batch-cooking", "vegetarian", "budget-friendly", "mexican"],
            "ingredients": [
                {"name": "Rice", "quantity": "3 cups", "category": "pantry"},
                {"name": "Black beans", "quantity": "3 cans", "category": "pantry"},
                {"name": "Onion", "quantity": "2", "category": "produce"},
                {"name": "Garlic", "quantity": "6 cloves", "category": "produce"},
                {"name": "Cumin", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Paprika", "quantity": "1 tbsp", "category": "pantry"},
                {"name": "Vegetable broth", "quantity": "4 cups", "category": "pantry"},
                {"name": "Lime", "quantity": "3", "category": "produce"}
            ],
            "instructions": [
                "Sauté diced onion and garlic.",
                "Add rice and toast for 2 minutes.",
                "Add cumin, paprika, broth.",
                "Simmer covered for 20 minutes.",
                "Stir in drained beans and lime juice.",
                "Fluff with fork and divide into portions."
            ],
            "cuisine": "Mexican",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Burrito Bowls",
            "description": "Build your own burrito bowl with rice & beans base.",
            "prep_time": "10 mins",
            "cook_time": "5 mins",
            "servings": 4,
            "batch_base_id": rice_beans_base_id,
            "tags": ["quick", "vegetarian", "customizable", "from-batch"],
            "ingredients": [
                {"name": "Rice & beans base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Lettuce", "quantity": "1 head", "category": "produce"},
                {"name": "Tomatoes", "quantity": "3", "category": "produce"},
                {"name": "Avocado", "quantity": "2", "category": "produce"},
                {"name": "Cheddar cheese", "quantity": "200g", "category": "dairy"},
                {"name": "Sour cream", "quantity": "1 cup", "category": "dairy"},
                {"name": "Salsa", "quantity": "1 cup", "category": "pantry"}
            ],
            "instructions": [
                "Warm rice & beans base.",
                "Chop lettuce and tomatoes.",
                "Slice avocado.",
                "Build bowls with base and toppings.",
                "Customize with your favorites!"
            ],
            "cuisine": "Mexican",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Loaded Nachos",
            "description": "Game day nachos using your rice & beans base.",
            "prep_time": "5 mins",
            "cook_time": "10 mins",
            "servings": 4,
            "batch_base_id": rice_beans_base_id,
            "tags": ["quick", "snack", "from-batch"],
            "ingredients": [
                {"name": "Rice & beans base", "quantity": "2 portions", "category": "pantry"},
                {"name": "Tortilla chips", "quantity": "1 large bag", "category": "pantry"},
                {"name": "Cheddar cheese", "quantity": "300g", "category": "dairy"},
                {"name": "Jalapeños", "quantity": "1/2 cup", "category": "produce"},
                {"name": "Sour cream", "quantity": "1 cup", "category": "dairy"},
                {"name": "Guacamole", "quantity": "1 cup", "category": "produce"}
            ],
            "instructions": [
                "Preheat oven to 200°C (400°F).",
                "Spread chips on baking sheet.",
                "Top with rice & beans base and cheese.",
                "Bake 8-10 minutes until cheese melts.",
                "Top with jalapeños, sour cream, and guacamole."
            ],
            "cuisine": "Mexican",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        
        # ==================== ADDITIONAL QUICK RECIPES ====================
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "10-Minute Pad Thai",
            "description": "Quick and authentic pad thai with simple ingredients.",
            "prep_time": "5 mins",
            "cook_time": "5 mins",
            "servings": 4,
            "tags": ["quick", "asian", "weeknight"],
            "ingredients": [
                {"name": "Rice noodles", "quantity": "400g", "category": "pantry"},
                {"name": "Eggs", "quantity": "3", "category": "dairy"},
                {"name": "Bean sprouts", "quantity": "200g", "category": "produce"},
                {"name": "Peanuts", "quantity": "1/2 cup", "category": "pantry"},
                {"name": "Lime", "quantity": "2", "category": "produce"},
                {"name": "Fish sauce", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Tamarind paste", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Green onions", "quantity": "4", "category": "produce"}
            ],
            "instructions": [
                "Soak noodles in hot water 5 minutes.",
                "Scramble eggs in wok, set aside.",
                "Stir-fry drained noodles with fish sauce and tamarind.",
                "Add eggs, bean sprouts, peanuts.",
                "Serve with lime and green onions."
            ],
            "cuisine": "Thai",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Greek Salad with Chickpeas",
            "description": "Fresh Mediterranean salad with protein-packed chickpeas.",
            "prep_time": "15 mins",
            "cook_time": "0 mins",
            "servings": 4,
            "tags": ["no-cook", "vegetarian", "healthy", "lunch"],
            "ingredients": [
                {"name": "Chickpeas", "quantity": "2 cans", "category": "pantry"},
                {"name": "Cucumber", "quantity": "2", "category": "produce"},
                {"name": "Cherry tomatoes", "quantity": "400g", "category": "produce"},
                {"name": "Red onion", "quantity": "1", "category": "produce"},
                {"name": "Feta cheese", "quantity": "200g", "category": "dairy"},
                {"name": "Kalamata olives", "quantity": "1 cup", "category": "pantry"},
                {"name": "Olive oil", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Lemon", "quantity": "2", "category": "produce"}
            ],
            "instructions": [
                "Chop cucumber, tomatoes, and onion.",
                "Drain and rinse chickpeas.",
                "Combine all vegetables and chickpeas in bowl.",
                "Add olives and crumbled feta.",
                "Dress with olive oil and lemon juice.",
                "Season with oregano, salt, and pepper."
            ],
            "cuisine": "Greek",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Honey Garlic Chicken Thighs",
            "description": "Sweet and savory chicken perfect with rice or vegetables.",
            "prep_time": "10 mins",
            "cook_time": "25 mins",
            "servings": 4,
            "tags": ["easy", "protein", "weeknight"],
            "ingredients": [
                {"name": "Chicken thighs", "quantity": "8 pieces", "category": "meat"},
                {"name": "Honey", "quantity": "1/3 cup", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Garlic", "quantity": "6 cloves", "category": "produce"},
                {"name": "Ginger", "quantity": "1 inch", "category": "produce"},
                {"name": "Sesame seeds", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Green onions", "quantity": "3", "category": "produce"}
            ],
            "instructions": [
                "Mix honey, soy sauce, minced garlic, and ginger.",
                "Season chicken with salt and pepper.",
                "Sear chicken skin-side down in hot pan, 5 minutes.",
                "Flip and add honey garlic sauce.",
                "Simmer 15-20 minutes until cooked through.",
                "Garnish with sesame seeds and green onions."
            ],
            "cuisine": "Asian Fusion",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "One-Pot Mushroom Risotto",
            "description": "Creamy risotto without constant stirring!",
            "prep_time": "10 mins",
            "cook_time": "30 mins",
            "servings": 4,
            "tags": ["vegetarian", "comfort-food", "one-pot"],
            "ingredients": [
                {"name": "Arborio rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Mushrooms", "quantity": "500g", "category": "produce"},
                {"name": "Onion", "quantity": "1", "category": "produce"},
                {"name": "Garlic", "quantity": "4 cloves", "category": "produce"},
                {"name": "White wine", "quantity": "1/2 cup", "category": "pantry"},
                {"name": "Vegetable broth", "quantity": "5 cups", "category": "pantry"},
                {"name": "Parmesan", "quantity": "150g", "category": "dairy"},
                {"name": "Butter", "quantity": "3 tbsp", "category": "dairy"}
            ],
            "instructions": [
                "Sauté sliced mushrooms until golden, set aside.",
                "Sauté diced onion and garlic in butter.",
                "Add rice and toast 2 minutes.",
                "Add wine and cook until absorbed.",
                "Add all broth at once, cover, simmer 20 minutes.",
                "Stir in mushrooms and parmesan.",
                "Let stand 5 minutes before serving."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Korean Beef Bowl",
            "description": "Quick Korean-inspired beef bowl with vegetables.",
            "prep_time": "10 mins",
            "cook_time": "15 mins",
            "servings": 4,
            "tags": ["quick", "asian", "protein"],
            "ingredients": [
                {"name": "Ground beef", "quantity": "500g", "category": "meat"},
                {"name": "Rice", "quantity": "2 cups", "category": "pantry"},
                {"name": "Soy sauce", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Brown sugar", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Sesame oil", "quantity": "2 tbsp", "category": "pantry"},
                {"name": "Garlic", "quantity": "4 cloves", "category": "produce"},
                {"name": "Ginger", "quantity": "1 inch", "category": "produce"},
                {"name": "Broccoli", "quantity": "1 head", "category": "produce"},
                {"name": "Carrot", "quantity": "2", "category": "produce"}
            ],
            "instructions": [
                "Cook rice according to package directions.",
                "Brown ground beef with garlic and ginger.",
                "Add soy sauce, brown sugar, and sesame oil.",
                "Steam broccoli and slice carrots.",
                "Serve beef over rice with vegetables.",
                "Garnish with sesame seeds and green onions."
            ],
            "cuisine": "Korean",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Caprese Chicken",
            "description": "Italian-style chicken with tomatoes, mozzarella, and basil.",
            "prep_time": "10 mins",
            "cook_time": "20 mins",
            "servings": 4,
            "tags": ["italian", "protein", "quick"],
            "ingredients": [
                {"name": "Chicken breast", "quantity": "4 pieces", "category": "meat"},
                {"name": "Mozzarella", "quantity": "200g", "category": "dairy"},
                {"name": "Tomatoes", "quantity": "4", "category": "produce"},
                {"name": "Fresh basil", "quantity": "1 bunch", "category": "produce"},
                {"name": "Balsamic vinegar", "quantity": "3 tbsp", "category": "pantry"},
                {"name": "Olive oil", "quantity": "3 tbsp", "category": "pantry"}
            ],
            "instructions": [
                "Season and sear chicken breasts in olive oil.",
                "Top each with sliced tomato and mozzarella.",
                "Transfer to oven and bake at 200°C for 15 minutes.",
                "Drizzle with balsamic vinegar.",
                "Top with fresh basil before serving."
            ],
            "cuisine": "Italian",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Lentil Soup",
            "description": "Hearty and healthy lentil soup perfect for meal prep.",
            "prep_time": "10 mins",
            "cook_time": "35 mins",
            "servings": 6,
            "tags": ["vegetarian", "healthy", "freezer-friendly", "budget"],
            "ingredients": [
                {"name": "Red lentils", "quantity": "2 cups", "category": "pantry"},
                {"name": "Carrots", "quantity": "3", "category": "produce"},
                {"name": "Celery", "quantity": "3 stalks", "category": "produce"},
                {"name": "Onion", "quantity": "2", "category": "produce"},
                {"name": "Garlic", "quantity": "4 cloves", "category": "produce"},
                {"name": "Vegetable broth", "quantity": "6 cups", "category": "pantry"},
                {"name": "Cumin", "quantity": "2 tsp", "category": "pantry"},
                {"name": "Lemon", "quantity": "1", "category": "produce"}
            ],
            "instructions": [
                "Sauté diced onion, carrots, and celery.",
                "Add garlic and cumin, cook 1 minute.",
                "Add lentils and broth.",
                "Simmer 30 minutes until lentils are soft.",
                "Blend partially for creamy texture (optional).",
                "Finish with lemon juice."
            ],
            "cuisine": "Mediterranean",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Fish Tacos with Slaw",
            "description": "Light and fresh fish tacos with crunchy slaw.",
            "prep_time": "15 mins",
            "cook_time": "10 mins",
            "servings": 4,
            "tags": ["quick", "healthy", "mexican"],
            "ingredients": [
                {"name": "White fish fillets", "quantity": "500g", "category": "meat"},
                {"name": "Tortillas", "quantity": "8", "category": "pantry"},
                {"name": "Cabbage", "quantity": "1/2 head", "category": "produce"},
                {"name": "Lime", "quantity": "3", "category": "produce"},
                {"name": "Cilantro", "quantity": "1 bunch", "category": "produce"},
                {"name": "Sour cream", "quantity": "1/2 cup", "category": "dairy"},
                {"name": "Chili powder", "quantity": "2 tsp", "category": "pantry"}
            ],
            "instructions": [
                "Season fish with chili powder, salt, pepper.",
                "Grill or pan-fry fish 3-4 minutes per side.",
                "Shred cabbage and toss with lime juice and cilantro.",
                "Warm tortillas.",
                "Flake fish and build tacos with slaw.",
                "Top with sour cream and extra lime."
            ],
            "cuisine": "Mexican",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        },
        {
            "recipe_id": f"recipe_{uuid.uuid4().hex[:12]}",
            "user_id": None,
            "name": "Buddha Bowl",
            "description": "Colorful and nutritious grain bowl with roasted vegetables.",
            "prep_time": "15 mins",
            "cook_time": "25 mins",
            "servings": 4,
            "tags": ["vegetarian", "healthy", "meal-prep"],
            "ingredients": [
                {"name": "Quinoa", "quantity": "2 cups", "category": "pantry"},
                {"name": "Sweet potato", "quantity": "2 large", "category": "produce"},
                {"name": "Chickpeas", "quantity": "1 can", "category": "pantry"},
                {"name": "Kale", "quantity": "200g", "category": "produce"},
                {"name": "Avocado", "quantity": "2", "category": "produce"},
                {"name": "Tahini", "quantity": "1/4 cup", "category": "pantry"},
                {"name": "Lemon", "quantity": "2", "category": "produce"}
            ],
            "instructions": [
                "Cook quinoa according to package.",
                "Roast diced sweet potato at 220°C for 25 minutes.",
                "Roast drained chickpeas alongside for crispy texture.",
                "Massage kale with lemon juice.",
                "Build bowls with quinoa, sweet potato, chickpeas, kale.",
                "Top with sliced avocado and tahini dressing."
            ],
            "cuisine": "Modern",
            "is_user_created": False,
            "created_at": datetime.now(timezone.utc)
        }
    ]
    
    return recipes
