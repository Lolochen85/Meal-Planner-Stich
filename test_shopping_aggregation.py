#!/usr/bin/env python3
"""
Focused test for Shopping List Aggregation Feature
Tests the improved shopping list aggregation functionality
"""

import requests
import json
import subprocess
import sys
from datetime import datetime

# Configuration
BACKEND_URL = "https://recipe-compass-2.preview.emergentagent.com/api"
DB_NAME = "test_database"

def setup_test_user():
    """Create test user and session in MongoDB"""
    print("🔧 Setting up test user and session...")
    
    # Generate unique identifiers
    timestamp = int(datetime.now().timestamp() * 1000)
    user_id = f"test-user-{timestamp}"
    session_token = f"test_session_{timestamp}"
    email = f"test.user.{timestamp}@example.com"
    
    # MongoDB script to create test user and session
    mongo_script = f"""
use('{DB_NAME}');
var userId = '{user_id}';
var sessionToken = '{session_token}';
db.users.insertOne({{
  user_id: userId,
  email: '{email}',
  name: 'Test User',
  picture: 'https://via.placeholder.com/150',
  created_at: new Date()
}});
db.user_sessions.insertOne({{
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000),
  created_at: new Date()
}});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"""
    
    try:
        # Execute MongoDB script
        result = subprocess.run(
            ["mongosh", "--eval", mongo_script],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            print(f"✅ Test user created successfully")
            print(f"   User ID: {user_id}")
            print(f"   Session Token: {session_token[:20]}...")
            return session_token, user_id
        else:
            print(f"❌ Failed to create test user: {result.stderr}")
            return None, None
            
    except Exception as e:
        print(f"❌ Error setting up test user: {str(e)}")
        return None, None

def cleanup_test_data():
    """Clean up test data from MongoDB"""
    print("🧹 Cleaning up test data...")
    
    cleanup_script = f"""
use('{DB_NAME}');
db.users.deleteMany({{email: /test\\.user\\./}});
db.user_sessions.deleteMany({{session_token: /test_session/}});
db.recipes.deleteMany({{user_id: /test-user-/}});
db.meal_plans.deleteMany({{user_id: /test-user-/}});
print('Test data cleaned up');
"""
    
    try:
        subprocess.run(["mongosh", "--eval", cleanup_script], timeout=30)
        print("✅ Test data cleaned up")
    except Exception as e:
        print(f"⚠️  Warning: Could not clean up test data: {str(e)}")

def make_request(method, endpoint, session_token, data=None):
    """Make authenticated API request"""
    url = f"{BACKEND_URL}{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {session_token}"
    }
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        elif method.upper() == "DELETE":
            response = requests.delete(url, headers=headers, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        return response
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {str(e)}")
        return None

def test_shopping_list_aggregation():
    """Test shopping list ingredient aggregation feature"""
    print("🧮 Testing Shopping List Aggregation Feature")
    print("=" * 60)
    
    # Setup test user
    session_token, user_id = setup_test_user()
    if not session_token:
        print("❌ Failed to setup test user")
        return False
    
    try:
        # Create test recipes with overlapping ingredients
        print("\n📝 Creating test recipes with overlapping ingredients...")
        
        # Recipe 1: Pasta with olive oil and garlic
        recipe1 = {
            "name": "Simple Pasta",
            "description": "Basic pasta dish",
            "prep_time": "5 mins",
            "cook_time": "15 mins",
            "servings": 2,
            "ingredients": [
                {"name": "olive oil", "quantity": "2 tbsp", "category": "Oils & Condiments"},
                {"name": "garlic", "quantity": "2 cloves", "category": "Fresh Produce"},
                {"name": "pasta", "quantity": "200g", "category": "Pasta, Rice & Grains"},
                {"name": "tuna", "quantity": "1 tin", "category": "Canned & Jarred"}
            ],
            "instructions": ["Cook pasta", "Add oil and garlic", "Serve"]
        }
        
        # Recipe 2: Garlic bread with more olive oil
        recipe2 = {
            "name": "Garlic Bread",
            "description": "Crispy garlic bread",
            "prep_time": "10 mins", 
            "cook_time": "10 mins",
            "servings": 4,
            "ingredients": [
                {"name": "olive oil", "quantity": "3 tbsp", "category": "Oils & Condiments"},
                {"name": "garlic", "quantity": "3 cloves", "category": "Fresh Produce"},
                {"name": "bread", "quantity": "1 loaf", "category": "Bakery"},
                {"name": "tuna", "quantity": "4 tins", "category": "Canned & Jarred"}
            ],
            "instructions": ["Mix oil and garlic", "Spread on bread", "Bake"]
        }
        
        # Recipe 3: Chicken with different units
        recipe3 = {
            "name": "Chicken Dish",
            "description": "Simple chicken",
            "prep_time": "15 mins",
            "cook_time": "25 mins", 
            "servings": 3,
            "ingredients": [
                {"name": "chicken", "quantity": "100g", "category": "Meat & Poultry"},
                {"name": "olive oil", "quantity": "1 tbsp", "category": "Oils & Condiments"}
            ],
            "instructions": ["Cook chicken with oil"]
        }
        
        # Create the test recipes
        recipe_ids = []
        for i, recipe in enumerate([recipe1, recipe2, recipe3], 1):
            response = make_request("POST", "/recipes", session_token, data=recipe)
            if response and response.status_code == 200:
                recipe_data = response.json()
                recipe_ids.append(recipe_data["recipe_id"])
                print(f"✅ Created test recipe {i}: {recipe['name']}")
            else:
                print(f"❌ Failed to create test recipe {i}")
                return False
        
        # Create meal plan with multiple recipes for different days
        print("\n📅 Creating meal plan with multiple recipes...")
        week_start = "2025-02-10"  # Different week to avoid conflicts
        meal_plan = {
            "week_start_date": week_start,
            "meals": {
                "monday": recipe_ids[0],     # Simple Pasta (2 tbsp olive oil, 2 cloves garlic, 1 tin tuna)
                "tuesday": recipe_ids[1],    # Garlic Bread (3 tbsp olive oil, 3 cloves garlic, 4 tins tuna)
                "wednesday": recipe_ids[2],  # Chicken (1 tbsp olive oil)
                "thursday": None,
                "friday": None,
                "saturday": None,
                "sunday": None
            }
        }
        
        response = make_request("POST", "/meal-plans", session_token, data=meal_plan)
        if not (response and response.status_code == 200):
            print("❌ Failed to create meal plan for aggregation test")
            return False
        
        print("✅ Created meal plan successfully")
        
        # Generate shopping list and test aggregation
        print("\n🛒 Generating shopping list and testing aggregation...")
        response = make_request("POST", "/shopping-list/generate", session_token, data={"week_start_date": week_start})
        
        if not (response and response.status_code == 200):
            status_code = response.status_code if response else "No response"
            print(f"❌ Shopping list generation failed: Status {status_code}")
            return False
        
        shopping_data = response.json()
        if "items" not in shopping_data or not isinstance(shopping_data["items"], list):
            print("❌ Invalid shopping list response format")
            return False
        
        items = shopping_data["items"]
        print(f"✅ Generated shopping list with {len(items)} items")
        
        # Display all items
        print("\n📋 Shopping List Items:")
        for item in items:
            name = item.get("name", "Unknown")
            quantity = item.get("quantity", "Unknown")
            category = item.get("category", "Unknown")
            print(f"  • {name}: {quantity} ({category})")
        
        # Test aggregation logic
        print("\n🧮 Testing Aggregation Logic:")
        aggregation_results = []
        
        # Test 1: Olive oil aggregation (2 + 3 + 1 = 6 tbsp)
        olive_oil_item = None
        for item in items:
            if "olive oil" in item.get("name", "").lower():
                olive_oil_item = item
                break
        
        if olive_oil_item:
            quantity = olive_oil_item.get("quantity", "")
            print(f"  Olive oil quantity: {quantity}")
            
            if "6" in quantity and "tbsp" in quantity:
                print("  ✅ Olive oil aggregation CORRECT (expected 6 tbsp)")
                aggregation_results.append(True)
            else:
                print(f"  ❌ Olive oil aggregation INCORRECT (expected 6 tbsp, got {quantity})")
                aggregation_results.append(False)
        else:
            print("  ❌ Olive oil not found in shopping list")
            aggregation_results.append(False)
        
        # Test 2: Garlic aggregation (2 + 3 = 5 cloves)
        garlic_item = None
        for item in items:
            if "garlic" in item.get("name", "").lower():
                garlic_item = item
                break
        
        if garlic_item:
            quantity = garlic_item.get("quantity", "")
            print(f"  Garlic quantity: {quantity}")
            
            if "5" in quantity and "clove" in quantity:
                print("  ✅ Garlic aggregation CORRECT (expected 5 cloves)")
                aggregation_results.append(True)
            else:
                print(f"  ❌ Garlic aggregation INCORRECT (expected 5 cloves, got {quantity})")
                aggregation_results.append(False)
        else:
            print("  ❌ Garlic not found in shopping list")
            aggregation_results.append(False)
        
        # Test 3: Tuna aggregation (1 + 4 = 5 tins, should normalize "tin" and "tins")
        tuna_item = None
        for item in items:
            if "tuna" in item.get("name", "").lower():
                tuna_item = item
                break
        
        if tuna_item:
            quantity = tuna_item.get("quantity", "")
            print(f"  Tuna quantity: {quantity}")
            
            if "5" in quantity and "tin" in quantity:
                print("  ✅ Tuna aggregation CORRECT (expected 5 tins)")
                aggregation_results.append(True)
            else:
                print(f"  ❌ Tuna aggregation INCORRECT (expected 5 tins, got {quantity})")
                aggregation_results.append(False)
        else:
            print("  ❌ Tuna not found in shopping list")
            aggregation_results.append(False)
        
        # Test 4: Response structure validation
        print("\n🔍 Testing Response Structure:")
        structure_valid = True
        for item in items:
            if not isinstance(item, dict):
                structure_valid = False
                break
                
            required_fields = ["name", "quantity", "category"]
            for field in required_fields:
                if field not in item:
                    structure_valid = False
                    break
        
        if structure_valid:
            print("  ✅ All items have required fields (name, quantity, category)")
            aggregation_results.append(True)
        else:
            print("  ❌ Some items missing required fields")
            aggregation_results.append(False)
        
        # Test 5: Quantity formatting (no raw "+" signs)
        print("\n📐 Testing Quantity Formatting:")
        formatting_valid = True
        for item in items:
            quantity = item.get("quantity", "")
            if "+" in quantity:
                formatting_valid = False
                print(f"  ❌ Found unformatted quantity: {quantity} for {item.get('name')}")
                break
        
        if formatting_valid:
            print("  ✅ No raw addition signs found in quantities")
            aggregation_results.append(True)
        else:
            print("  ❌ Found raw addition signs in quantities")
            aggregation_results.append(False)
        
        # Clean up test recipes
        print("\n🧹 Cleaning up test recipes...")
        for recipe_id in recipe_ids:
            make_request("DELETE", f"/recipes/{recipe_id}", session_token)
        
        # Final results
        print("\n" + "=" * 60)
        print("🏁 AGGREGATION TEST RESULTS")
        print("=" * 60)
        
        all_passed = all(aggregation_results)
        passed_count = sum(aggregation_results)
        total_count = len(aggregation_results)
        
        if all_passed:
            print(f"🎉 ALL TESTS PASSED ({passed_count}/{total_count})")
            print("\n✅ Shopping List Aggregation Feature is working correctly!")
            print("   • Ingredients from multiple recipes are properly combined")
            print("   • Quantities with same units are added together")
            print("   • Unit normalization works (tin/tins)")
            print("   • Response structure is valid")
            print("   • Quantity formatting is clean")
        else:
            print(f"💥 SOME TESTS FAILED ({passed_count}/{total_count})")
            print("❌ Shopping List Aggregation Feature has issues")
        
        return all_passed
        
    finally:
        cleanup_test_data()

def main():
    """Main function to run aggregation test"""
    success = test_shopping_list_aggregation()
    
    if success:
        print("\n🎉 Shopping List Aggregation test completed successfully!")
        sys.exit(0)
    else:
        print("\n💥 Shopping List Aggregation test failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()