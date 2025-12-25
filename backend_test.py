#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Weekly Meal Planner App
Tests all backend endpoints with proper authentication
"""

import requests
import json
import subprocess
import sys
from datetime import datetime, timedelta
import uuid

# Configuration
BACKEND_URL = "https://recipe-planner-10.preview.emergentagent.com/api"
DB_NAME = "test_database"

class MealPlannerAPITester:
    def __init__(self):
        self.session_token = None
        self.user_id = None
        self.test_results = {}
        
    def setup_test_user(self):
        """Create test user and session in MongoDB following auth_testing.md playbook"""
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
                self.session_token = session_token
                self.user_id = user_id
                print(f"✅ Test user created successfully")
                print(f"   User ID: {user_id}")
                print(f"   Session Token: {session_token[:20]}...")
                return True
            else:
                print(f"❌ Failed to create test user: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"❌ Error setting up test user: {str(e)}")
            return False
    
    def cleanup_test_data(self):
        """Clean up test data from MongoDB"""
        print("🧹 Cleaning up test data...")
        
        cleanup_script = f"""
use('{DB_NAME}');
db.users.deleteMany({{email: /test\\.user\\./}});
db.user_sessions.deleteMany({{session_token: /test_session/}});
db.fridge_items.deleteMany({{user_id: /test-user-/}});
db.recipes.deleteMany({{user_id: /test-user-/}});
db.meal_plans.deleteMany({{user_id: /test-user-/}});
print('Test data cleaned up');
"""
        
        try:
            subprocess.run(["mongosh", "--eval", cleanup_script], timeout=30)
            print("✅ Test data cleaned up")
        except Exception as e:
            print(f"⚠️  Warning: Could not clean up test data: {str(e)}")
    
    def make_request(self, method, endpoint, data=None, params=None):
        """Make authenticated API request"""
        url = f"{BACKEND_URL}{endpoint}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.session_token}"
        }
        
        try:
            if method.upper() == "GET":
                response = requests.get(url, headers=headers, params=params, timeout=30)
            elif method.upper() == "POST":
                response = requests.post(url, headers=headers, json=data, timeout=30)
            elif method.upper() == "PUT":
                response = requests.put(url, headers=headers, json=data, timeout=30)
            elif method.upper() == "DELETE":
                response = requests.delete(url, headers=headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            return response
        except requests.exceptions.RequestException as e:
            print(f"❌ Request failed: {str(e)}")
            return None
    
    def test_health_check(self):
        """Test health check endpoint"""
        print("\n🏥 Testing Health Check...")
        
        try:
            response = requests.get(f"{BACKEND_URL}/health", timeout=10)
            if response.status_code == 200:
                data = response.json()
                if "status" in data and data["status"] == "ok":
                    print("✅ Health check passed")
                    self.test_results["health_check"] = {"status": "pass", "details": "Health endpoint working"}
                    return True
                else:
                    print(f"❌ Health check failed: Invalid response format")
                    self.test_results["health_check"] = {"status": "fail", "details": "Invalid response format"}
                    return False
            else:
                print(f"❌ Health check failed: Status {response.status_code}")
                self.test_results["health_check"] = {"status": "fail", "details": f"Status {response.status_code}"}
                return False
        except Exception as e:
            print(f"❌ Health check error: {str(e)}")
            self.test_results["health_check"] = {"status": "fail", "details": str(e)}
            return False
    
    def test_authentication(self):
        """Test authentication endpoints"""
        print("\n🔐 Testing Authentication...")
        
        # Test /api/auth/me
        print("Testing GET /api/auth/me...")
        response = self.make_request("GET", "/auth/me")
        
        if response and response.status_code == 200:
            user_data = response.json()
            if "user_id" in user_data and user_data["user_id"] == self.user_id:
                print("✅ GET /api/auth/me passed")
                auth_me_result = {"status": "pass", "details": "Auth endpoint working correctly"}
            else:
                print(f"❌ GET /api/auth/me failed: Invalid user data")
                auth_me_result = {"status": "fail", "details": "Invalid user data returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/auth/me failed: Status {status_code}")
            auth_me_result = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test /api/auth/logout
        print("Testing POST /api/auth/logout...")
        response = self.make_request("POST", "/auth/logout")
        
        if response and response.status_code == 200:
            print("✅ POST /api/auth/logout passed")
            auth_logout_result = {"status": "pass", "details": "Logout endpoint working"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/auth/logout failed: Status {status_code}")
            auth_logout_result = {"status": "fail", "details": f"Status {status_code}"}
        
        self.test_results["authentication"] = {
            "auth_me": auth_me_result,
            "auth_logout": auth_logout_result
        }
        
        return auth_me_result["status"] == "pass" and auth_logout_result["status"] == "pass"
    
    def test_fridge_items(self):
        """Test fridge items CRUD operations"""
        print("\n🥬 Testing Fridge Items CRUD...")
        
        results = {}
        
        # Test POST - Create fridge item
        print("Testing POST /api/fridge-items...")
        test_item = {
            "name": "Fresh Milk",
            "quantity": "1L",
            "category": "dairy",
            "expiry_date": "2025-02-15"
        }
        
        response = self.make_request("POST", "/fridge-items", data=test_item)
        if response and response.status_code == 200:
            created_item = response.json()
            item_id = created_item.get("item_id")
            if item_id:
                print("✅ POST /api/fridge-items passed")
                results["create"] = {"status": "pass", "details": "Item created successfully"}
            else:
                print("❌ POST /api/fridge-items failed: No item_id returned")
                results["create"] = {"status": "fail", "details": "No item_id returned"}
                item_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/fridge-items failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            item_id = None
        
        # Test GET - List fridge items
        print("Testing GET /api/fridge-items...")
        response = self.make_request("GET", "/fridge-items")
        if response and response.status_code == 200:
            items = response.json()
            if isinstance(items, list) and len(items) > 0:
                print(f"✅ GET /api/fridge-items passed ({len(items)} items)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(items)} items"}
            else:
                print("❌ GET /api/fridge-items failed: No items returned")
                results["list"] = {"status": "fail", "details": "No items returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/fridge-items failed: Status {status_code}")
            results["list"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test PUT - Update fridge item (if we have an item_id)
        if item_id:
            print(f"Testing PUT /api/fridge-items/{item_id}...")
            update_data = {
                "name": "Fresh Milk Updated",
                "quantity": "2L",
                "category": "dairy",
                "expiry_date": "2025-02-20"
            }
            response = self.make_request("PUT", f"/fridge-items/{item_id}", data=update_data)
            if response and response.status_code == 200:
                print("✅ PUT /api/fridge-items passed")
                results["update"] = {"status": "pass", "details": "Item updated successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ PUT /api/fridge-items failed: Status {status_code}")
                results["update"] = {"status": "fail", "details": f"Status {status_code}"}
            
            # Test DELETE - Delete fridge item
            print(f"Testing DELETE /api/fridge-items/{item_id}...")
            response = self.make_request("DELETE", f"/fridge-items/{item_id}")
            if response and response.status_code == 200:
                print("✅ DELETE /api/fridge-items passed")
                results["delete"] = {"status": "pass", "details": "Item deleted successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ DELETE /api/fridge-items failed: Status {status_code}")
                results["delete"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["update"] = {"status": "skip", "details": "Skipped due to create failure"}
            results["delete"] = {"status": "skip", "details": "Skipped due to create failure"}
        
        self.test_results["fridge_items"] = results
        return all(r["status"] in ["pass", "skip"] for r in results.values())
    
    def test_recipes(self):
        """Test recipe management endpoints"""
        print("\n🍳 Testing Recipe Management...")
        
        results = {}
        
        # Test GET - List recipes (should include pre-populated recipes)
        print("Testing GET /api/recipes...")
        response = self.make_request("GET", "/recipes")
        if response and response.status_code == 200:
            recipes = response.json()
            if isinstance(recipes, list) and len(recipes) > 0:
                print(f"✅ GET /api/recipes passed ({len(recipes)} recipes)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(recipes)} recipes"}
                # Store a recipe ID for later tests
                recipe_id_for_get = recipes[0].get("recipe_id")
            else:
                print("❌ GET /api/recipes failed: No recipes returned")
                results["list"] = {"status": "fail", "details": "No recipes returned"}
                recipe_id_for_get = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/recipes failed: Status {status_code}")
            results["list"] = {"status": "fail", "details": f"Status {status_code}"}
            recipe_id_for_get = None
        
        # Test POST - Create custom recipe
        print("Testing POST /api/recipes...")
        test_recipe = {
            "name": "Test Custom Recipe",
            "description": "A test recipe for API testing",
            "prep_time": "10 mins",
            "cook_time": "15 mins",
            "servings": 2,
            "ingredients": [
                {"name": "Test Ingredient 1", "quantity": "1 cup", "category": "pantry"},
                {"name": "Test Ingredient 2", "quantity": "2 tbsp", "category": "produce"}
            ],
            "instructions": [
                "Step 1: Prepare ingredients",
                "Step 2: Cook according to instructions",
                "Step 3: Serve hot"
            ],
            "cuisine": "Test Cuisine"
        }
        
        response = self.make_request("POST", "/recipes", data=test_recipe)
        if response and response.status_code == 200:
            created_recipe = response.json()
            custom_recipe_id = created_recipe.get("recipe_id")
            if custom_recipe_id:
                print("✅ POST /api/recipes passed")
                results["create"] = {"status": "pass", "details": "Custom recipe created successfully"}
            else:
                print("❌ POST /api/recipes failed: No recipe_id returned")
                results["create"] = {"status": "fail", "details": "No recipe_id returned"}
                custom_recipe_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/recipes failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            custom_recipe_id = None
        
        # Test GET specific recipe
        if recipe_id_for_get:
            print(f"Testing GET /api/recipes/{recipe_id_for_get}...")
            response = self.make_request("GET", f"/recipes/{recipe_id_for_get}")
            if response and response.status_code == 200:
                recipe = response.json()
                if "recipe_id" in recipe and recipe["recipe_id"] == recipe_id_for_get:
                    print("✅ GET /api/recipes/{id} passed")
                    results["get_specific"] = {"status": "pass", "details": "Specific recipe retrieved successfully"}
                else:
                    print("❌ GET /api/recipes/{id} failed: Invalid recipe data")
                    results["get_specific"] = {"status": "fail", "details": "Invalid recipe data"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ GET /api/recipes/{recipe_id_for_get} failed: Status {status_code}")
                results["get_specific"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["get_specific"] = {"status": "skip", "details": "Skipped due to list failure"}
        
        # Test DELETE custom recipe
        if custom_recipe_id:
            print(f"Testing DELETE /api/recipes/{custom_recipe_id}...")
            response = self.make_request("DELETE", f"/recipes/{custom_recipe_id}")
            if response and response.status_code == 200:
                print("✅ DELETE /api/recipes passed")
                results["delete"] = {"status": "pass", "details": "Custom recipe deleted successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ DELETE /api/recipes failed: Status {status_code}")
                results["delete"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["delete"] = {"status": "skip", "details": "Skipped due to create failure"}
        
        self.test_results["recipes"] = results
        return all(r["status"] in ["pass", "skip"] for r in results.values())
    
    def test_ai_suggestions(self):
        """Test AI recipe suggestions"""
        print("\n🤖 Testing AI Recipe Suggestions...")
        
        # First, add some fridge items for AI to work with
        print("Adding fridge items for AI suggestions...")
        test_items = [
            {"name": "Chicken breast", "quantity": "500g", "category": "meat"},
            {"name": "Broccoli", "quantity": "1 head", "category": "produce"},
            {"name": "Rice", "quantity": "2 cups", "category": "pantry"}
        ]
        
        for item in test_items:
            self.make_request("POST", "/fridge-items", data=item)
        
        # Test AI suggestions
        print("Testing POST /api/recipes/ai-suggestions...")
        response = self.make_request("POST", "/recipes/ai-suggestions")
        
        if response and response.status_code == 200:
            suggestions_data = response.json()
            if "suggestions" in suggestions_data:
                suggestions = suggestions_data["suggestions"]
                if isinstance(suggestions, list) and len(suggestions) > 0:
                    print(f"✅ AI suggestions passed ({len(suggestions)} suggestions)")
                    self.test_results["ai_suggestions"] = {
                        "status": "pass", 
                        "details": f"Generated {len(suggestions)} AI recipe suggestions"
                    }
                    return True
                else:
                    print("❌ AI suggestions failed: No suggestions returned")
                    self.test_results["ai_suggestions"] = {
                        "status": "fail", 
                        "details": "No suggestions returned"
                    }
            else:
                print("❌ AI suggestions failed: Invalid response format")
                self.test_results["ai_suggestions"] = {
                    "status": "fail", 
                    "details": "Invalid response format"
                }
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ AI suggestions failed: Status {status_code}")
            self.test_results["ai_suggestions"] = {
                "status": "fail", 
                "details": f"Status {status_code}"
            }
        
        return False
    
    def test_meal_plans(self):
        """Test meal plan management"""
        print("\n📅 Testing Meal Plan Management...")
        
        results = {}
        
        # Get a recipe ID for meal planning
        response = self.make_request("GET", "/recipes")
        recipe_id = None
        if response and response.status_code == 200:
            recipes = response.json()
            if recipes:
                recipe_id = recipes[0]["recipe_id"]
        
        if not recipe_id:
            print("❌ Cannot test meal plans: No recipes available")
            self.test_results["meal_plans"] = {"status": "fail", "details": "No recipes available for meal planning"}
            return False
        
        # Test POST - Create meal plan
        print("Testing POST /api/meal-plans...")
        week_start = "2025-01-20"  # Monday
        test_meal_plan = {
            "week_start_date": week_start,
            "meals": {
                "monday": {"breakfast": recipe_id, "lunch": None, "dinner": recipe_id},
                "tuesday": {"breakfast": None, "lunch": recipe_id, "dinner": None},
                "wednesday": {"breakfast": recipe_id, "lunch": recipe_id, "dinner": recipe_id},
                "thursday": {"breakfast": None, "lunch": None, "dinner": recipe_id},
                "friday": {"breakfast": recipe_id, "lunch": None, "dinner": None},
                "saturday": {"breakfast": None, "lunch": recipe_id, "dinner": recipe_id},
                "sunday": {"breakfast": recipe_id, "lunch": recipe_id, "dinner": None}
            }
        }
        
        response = self.make_request("POST", "/meal-plans", data=test_meal_plan)
        if response and response.status_code == 200:
            created_plan = response.json()
            plan_id = created_plan.get("plan_id")
            if plan_id:
                print("✅ POST /api/meal-plans passed")
                results["create"] = {"status": "pass", "details": "Meal plan created successfully"}
            else:
                print("❌ POST /api/meal-plans failed: No plan_id returned")
                results["create"] = {"status": "fail", "details": "No plan_id returned"}
                plan_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/meal-plans failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            plan_id = None
        
        # Test GET - Get meal plans for specific week
        print(f"Testing GET /api/meal-plans?week_start_date={week_start}...")
        response = self.make_request("GET", "/meal-plans", params={"week_start_date": week_start})
        if response and response.status_code == 200:
            plans = response.json()
            if isinstance(plans, list) and len(plans) > 0:
                print(f"✅ GET /api/meal-plans passed ({len(plans)} plans)")
                results["get"] = {"status": "pass", "details": f"Retrieved {len(plans)} meal plans"}
            else:
                print("❌ GET /api/meal-plans failed: No plans returned")
                results["get"] = {"status": "fail", "details": "No plans returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/meal-plans failed: Status {status_code}")
            results["get"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test DELETE meal plan
        if plan_id:
            print(f"Testing DELETE /api/meal-plans/{plan_id}...")
            response = self.make_request("DELETE", f"/meal-plans/{plan_id}")
            if response and response.status_code == 200:
                print("✅ DELETE /api/meal-plans passed")
                results["delete"] = {"status": "pass", "details": "Meal plan deleted successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ DELETE /api/meal-plans failed: Status {status_code}")
                results["delete"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["delete"] = {"status": "skip", "details": "Skipped due to create failure"}
        
        self.test_results["meal_plans"] = results
        return all(r["status"] in ["pass", "skip"] for r in results.values())
    
    def test_shopping_list(self):
        """Test shopping list generation"""
        print("\n🛒 Testing Shopping List Generation...")
        
        # First create a meal plan with recipes
        response = self.make_request("GET", "/recipes")
        if not (response and response.status_code == 200):
            print("❌ Cannot test shopping list: No recipes available")
            self.test_results["shopping_list"] = {"status": "fail", "details": "No recipes available"}
            return False
        
        recipes = response.json()
        if not recipes:
            print("❌ Cannot test shopping list: No recipes found")
            self.test_results["shopping_list"] = {"status": "fail", "details": "No recipes found"}
            return False
        
        recipe_id = recipes[0]["recipe_id"]
        week_start = "2025-01-27"  # Different week to avoid conflicts
        
        # Create meal plan
        meal_plan = {
            "week_start_date": week_start,
            "meals": {
                "monday": {"breakfast": recipe_id, "lunch": None, "dinner": recipe_id},
                "tuesday": {"breakfast": None, "lunch": recipe_id, "dinner": None}
            }
        }
        
        response = self.make_request("POST", "/meal-plans", data=meal_plan)
        if not (response and response.status_code == 200):
            print("❌ Cannot test shopping list: Failed to create meal plan")
            self.test_results["shopping_list"] = {"status": "fail", "details": "Failed to create meal plan"}
            return False
        
        # Test shopping list generation
        print("Testing POST /api/shopping-list/generate...")
        response = self.make_request("POST", "/shopping-list/generate", data={"week_start_date": week_start})
        
        if response and response.status_code == 200:
            shopping_data = response.json()
            if "items" in shopping_data and isinstance(shopping_data["items"], list):
                items_count = len(shopping_data["items"])
                print(f"✅ Shopping list generation passed ({items_count} items)")
                self.test_results["shopping_list"] = {
                    "status": "pass", 
                    "details": f"Generated shopping list with {items_count} items"
                }
                return True
            else:
                print("❌ Shopping list generation failed: Invalid response format")
                self.test_results["shopping_list"] = {
                    "status": "fail", 
                    "details": "Invalid response format"
                }
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ Shopping list generation failed: Status {status_code}")
            self.test_results["shopping_list"] = {
                "status": "fail", 
                "details": f"Status {status_code}"
            }
        
        return False
    
    def run_all_tests(self):
        """Run all backend API tests"""
        print("🚀 Starting Weekly Meal Planner Backend API Tests")
        print("=" * 60)
        
        # Setup
        if not self.setup_test_user():
            print("❌ Failed to setup test user. Aborting tests.")
            return False
        
        try:
            # Run tests in order
            test_functions = [
                ("Health Check", self.test_health_check),
                ("Authentication", self.test_authentication),
                ("Fridge Items CRUD", self.test_fridge_items),
                ("Recipe Management", self.test_recipes),
                ("AI Recipe Suggestions", self.test_ai_suggestions),
                ("Meal Plan Management", self.test_meal_plans),
                ("Shopping List Generation", self.test_shopping_list)
            ]
            
            passed_tests = 0
            total_tests = len(test_functions)
            
            for test_name, test_func in test_functions:
                try:
                    if test_func():
                        passed_tests += 1
                except Exception as e:
                    print(f"❌ {test_name} failed with exception: {str(e)}")
                    self.test_results[test_name.lower().replace(" ", "_")] = {
                        "status": "fail", 
                        "details": f"Exception: {str(e)}"
                    }
            
            # Print summary
            print("\n" + "=" * 60)
            print("🏁 TEST SUMMARY")
            print("=" * 60)
            print(f"Passed: {passed_tests}/{total_tests}")
            
            for test_name, result in self.test_results.items():
                if isinstance(result, dict) and "status" in result:
                    status_icon = "✅" if result["status"] == "pass" else "❌" if result["status"] == "fail" else "⏭️"
                    print(f"{status_icon} {test_name.replace('_', ' ').title()}: {result['details']}")
                else:
                    # Handle nested results (like fridge_items)
                    print(f"\n📋 {test_name.replace('_', ' ').title()}:")
                    for sub_test, sub_result in result.items():
                        status_icon = "✅" if sub_result["status"] == "pass" else "❌" if sub_result["status"] == "fail" else "⏭️"
                        print(f"  {status_icon} {sub_test}: {sub_result['details']}")
            
            return passed_tests == total_tests
            
        finally:
            # Cleanup
            self.cleanup_test_data()

def main():
    """Main function to run tests"""
    tester = MealPlannerAPITester()
    success = tester.run_all_tests()
    
    if success:
        print("\n🎉 All tests passed!")
        sys.exit(0)
    else:
        print("\n💥 Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()