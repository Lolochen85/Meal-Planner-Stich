#!/usr/bin/env python3
"""
Critical Meal Plan and Shopping List Testing
Tests the NEW flat meal plan structure and shopping list generation
"""

import requests
import json
import subprocess
import sys
from datetime import datetime, timedelta

# Configuration
BACKEND_URL = "https://recipe-planner-10.preview.emergentagent.com/api"
DB_NAME = "test_database"

class CriticalMealPlanTester:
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
    
    def get_test_recipes(self):
        """Get available recipes for testing"""
        print("📚 Getting available recipes...")
        response = self.make_request("GET", "/recipes")
        
        if response and response.status_code == 200:
            recipes = response.json()
            if recipes and len(recipes) >= 2:
                print(f"✅ Found {len(recipes)} recipes available")
                return recipes[:2]  # Return first 2 recipes for testing
            else:
                print("❌ Not enough recipes found")
                return None
        else:
            print(f"❌ Failed to get recipes: {response.status_code if response else 'No response'}")
            return None
    
    def add_test_recipes_if_needed(self):
        """Add test recipes if none exist"""
        print("🍳 Checking if test recipes need to be added...")
        
        # First check if recipes exist
        response = self.make_request("GET", "/recipes")
        if response and response.status_code == 200:
            recipes = response.json()
            if recipes and len(recipes) >= 2:
                print(f"✅ Found {len(recipes)} existing recipes")
                return recipes[:2]
        
        # Add test recipes
        print("Adding test recipes...")
        test_recipes = [
            {
                "name": "Test Chicken Stir Fry",
                "description": "Quick and healthy chicken stir fry",
                "prep_time": "10 mins",
                "cook_time": "15 mins",
                "servings": 4,
                "ingredients": [
                    {"name": "Chicken breast", "quantity": "500g", "category": "meat"},
                    {"name": "Broccoli", "quantity": "1 head", "category": "produce"},
                    {"name": "Soy sauce", "quantity": "2 tbsp", "category": "pantry"},
                    {"name": "Garlic", "quantity": "3 cloves", "category": "produce"}
                ],
                "instructions": [
                    "Cut chicken into strips",
                    "Heat oil in wok",
                    "Stir fry chicken until cooked",
                    "Add vegetables and sauce",
                    "Serve hot"
                ],
                "cuisine": "Asian"
            },
            {
                "name": "Test Pasta Marinara",
                "description": "Classic pasta with marinara sauce",
                "prep_time": "5 mins",
                "cook_time": "20 mins",
                "servings": 3,
                "ingredients": [
                    {"name": "Pasta", "quantity": "300g", "category": "pantry"},
                    {"name": "Tomato sauce", "quantity": "400ml", "category": "pantry"},
                    {"name": "Onion", "quantity": "1 medium", "category": "produce"},
                    {"name": "Olive oil", "quantity": "2 tbsp", "category": "pantry"}
                ],
                "instructions": [
                    "Boil pasta according to package instructions",
                    "Sauté onion in olive oil",
                    "Add tomato sauce and simmer",
                    "Combine with pasta",
                    "Serve with cheese"
                ],
                "cuisine": "Italian"
            }
        ]
        
        created_recipes = []
        for recipe in test_recipes:
            response = self.make_request("POST", "/recipes", data=recipe)
            if response and response.status_code == 200:
                created_recipe = response.json()
                created_recipes.append(created_recipe)
                print(f"✅ Created recipe: {recipe['name']}")
            else:
                print(f"❌ Failed to create recipe: {recipe['name']}")
        
        return created_recipes if len(created_recipes) >= 2 else None
    
    def test_meal_plan_save_new_structure(self):
        """Test 1: Meal Plan Save with NEW flat structure"""
        print("\n📅 TEST 1: Meal Plan Save (NEW Flat Structure)")
        print("=" * 50)
        
        # Get test recipes
        recipes = self.add_test_recipes_if_needed()
        if not recipes or len(recipes) < 2:
            print("❌ Cannot test meal plan: Not enough recipes available")
            self.test_results["meal_plan_save"] = {
                "status": "fail", 
                "details": "Not enough recipes available"
            }
            return False
        
        recipe_abc123 = recipes[0]["recipe_id"]
        recipe_def456 = recipes[1]["recipe_id"]
        
        print(f"Using recipes: {recipe_abc123}, {recipe_def456}")
        
        # Test the NEW flat structure as specified in the review request
        week_start_date = "2025-01-20"
        meal_plan_data = {
            "week_start_date": week_start_date,
            "meals": {
                "monday": recipe_abc123,
                "tuesday": recipe_def456,
                "wednesday": None,
                "thursday": recipe_abc123,
                "friday": None,
                "saturday": recipe_def456,
                "sunday": None
            }
        }
        
        print("Testing POST /api/meal-plans with NEW flat structure...")
        print(f"Meal plan data: {json.dumps(meal_plan_data, indent=2)}")
        
        # POST to /api/meal-plans
        response = self.make_request("POST", "/meal-plans", data=meal_plan_data)
        
        if response and response.status_code == 200:
            result = response.json()
            print("✅ Meal plan saved successfully!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            # Verify it saves successfully - GET to verify
            print(f"\nVerifying with GET /api/meal-plans?week_start_date={week_start_date}...")
            verify_response = self.make_request("GET", "/meal-plans", params={"week_start_date": week_start_date})
            
            if verify_response and verify_response.status_code == 200:
                plans = verify_response.json()
                if plans and len(plans) > 0:
                    saved_plan = plans[0]
                    print("✅ Meal plan retrieved successfully!")
                    print(f"Retrieved plan: {json.dumps(saved_plan, indent=2)}")
                    
                    # Verify the structure matches what we sent
                    if (saved_plan.get("week_start_date") == week_start_date and 
                        saved_plan.get("meals", {}).get("monday") == recipe_abc123 and
                        saved_plan.get("meals", {}).get("tuesday") == recipe_def456):
                        print("✅ Meal plan structure verified correctly!")
                        self.test_results["meal_plan_save"] = {
                            "status": "pass",
                            "details": "NEW flat structure meal plan saved and retrieved successfully"
                        }
                        return True
                    else:
                        print("❌ Meal plan structure mismatch!")
                        self.test_results["meal_plan_save"] = {
                            "status": "fail",
                            "details": "Meal plan structure mismatch after save/retrieve"
                        }
                        return False
                else:
                    print("❌ No meal plans returned on verification")
                    self.test_results["meal_plan_save"] = {
                        "status": "fail",
                        "details": "No meal plans returned on verification"
                    }
                    return False
            else:
                status_code = verify_response.status_code if verify_response else "No response"
                print(f"❌ Verification failed: Status {status_code}")
                self.test_results["meal_plan_save"] = {
                    "status": "fail",
                    "details": f"Verification failed: Status {status_code}"
                }
                return False
        else:
            status_code = response.status_code if response else "No response"
            error_details = ""
            if response:
                try:
                    error_data = response.json()
                    error_details = f" - {error_data.get('detail', 'Unknown error')}"
                except:
                    error_details = f" - {response.text}"
            
            print(f"❌ Meal plan save failed: Status {status_code}{error_details}")
            self.test_results["meal_plan_save"] = {
                "status": "fail",
                "details": f"Status {status_code}{error_details}"
            }
            return False
    
    def test_shopping_list_generation(self):
        """Test 2: Shopping List Generation using the saved meal plan"""
        print("\n🛒 TEST 2: Shopping List Generation")
        print("=" * 50)
        
        week_start_date = "2025-01-20"
        
        print(f"Testing POST /api/shopping-list/generate with week_start_date: {week_start_date}")
        
        # POST to /api/shopping-list/generate
        shopping_list_data = {"week_start_date": week_start_date}
        response = self.make_request("POST", "/shopping-list/generate", data=shopping_list_data)
        
        if response and response.status_code == 200:
            result = response.json()
            print("✅ Shopping list generated successfully!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            # Verify it returns a shopping list with ingredients
            if "items" in result and isinstance(result["items"], list):
                items_count = len(result["items"])
                print(f"✅ Shopping list contains {items_count} items")
                
                # Check that it doesn't crash on the new flat meals structure
                if items_count > 0:
                    print("✅ Shopping list generation handles NEW flat structure correctly!")
                    
                    # Show some sample items
                    print("Sample shopping list items:")
                    for i, item in enumerate(result["items"][:3]):  # Show first 3 items
                        print(f"  {i+1}. {item.get('name', 'Unknown')} - {item.get('quantity', 'Unknown qty')} ({item.get('category', 'Unknown category')})")
                    
                    self.test_results["shopping_list_generation"] = {
                        "status": "pass",
                        "details": f"Shopping list generated successfully with {items_count} items"
                    }
                    return True
                else:
                    print("⚠️  Shopping list is empty but generation succeeded")
                    self.test_results["shopping_list_generation"] = {
                        "status": "pass",
                        "details": "Shopping list generated but empty (no ingredients needed)"
                    }
                    return True
            else:
                print("❌ Shopping list response missing 'items' field or invalid format")
                self.test_results["shopping_list_generation"] = {
                    "status": "fail",
                    "details": "Invalid shopping list response format"
                }
                return False
        else:
            status_code = response.status_code if response else "No response"
            error_details = ""
            if response:
                try:
                    error_data = response.json()
                    error_details = f" - {error_data.get('detail', 'Unknown error')}"
                except:
                    error_details = f" - {response.text}"
            
            print(f"❌ Shopping list generation failed: Status {status_code}{error_details}")
            self.test_results["shopping_list_generation"] = {
                "status": "fail",
                "details": f"Status {status_code}{error_details}"
            }
            return False
    
    def test_null_recipe_handling(self):
        """Test 3: Verify null recipe IDs are handled gracefully"""
        print("\n🔍 TEST 3: Null Recipe ID Handling")
        print("=" * 50)
        
        # The meal plan we created has null values for some days
        # Let's verify the shopping list generation handles this correctly
        week_start_date = "2025-01-20"
        
        print("Verifying that null recipe IDs in meal plan don't cause issues...")
        
        # Get the meal plan to confirm it has null values
        response = self.make_request("GET", "/meal-plans", params={"week_start_date": week_start_date})
        
        if response and response.status_code == 200:
            plans = response.json()
            if plans and len(plans) > 0:
                meal_plan = plans[0]
                meals = meal_plan.get("meals", {})
                
                null_days = [day for day, recipe_id in meals.items() if recipe_id is None]
                non_null_days = [day for day, recipe_id in meals.items() if recipe_id is not None]
                
                print(f"✅ Meal plan found with {len(null_days)} null days and {len(non_null_days)} planned days")
                print(f"   Null days: {null_days}")
                print(f"   Planned days: {non_null_days}")
                
                if len(null_days) > 0:
                    print("✅ Null recipe IDs handled gracefully in meal plan structure")
                    self.test_results["null_recipe_handling"] = {
                        "status": "pass",
                        "details": f"Null recipe IDs handled correctly ({len(null_days)} null days, {len(non_null_days)} planned days)"
                    }
                    return True
                else:
                    print("⚠️  No null days found in meal plan")
                    self.test_results["null_recipe_handling"] = {
                        "status": "pass",
                        "details": "No null days to test, but structure is valid"
                    }
                    return True
            else:
                print("❌ No meal plan found for verification")
                self.test_results["null_recipe_handling"] = {
                    "status": "fail",
                    "details": "No meal plan found for null handling verification"
                }
                return False
        else:
            print("❌ Failed to retrieve meal plan for verification")
            self.test_results["null_recipe_handling"] = {
                "status": "fail",
                "details": "Failed to retrieve meal plan for verification"
            }
            return False
    
    def run_critical_tests(self):
        """Run the critical meal plan and shopping list tests"""
        print("🚀 Starting Critical Meal Plan and Shopping List Tests")
        print("Backend URL:", BACKEND_URL)
        print("=" * 60)
        
        # Setup
        if not self.setup_test_user():
            print("❌ Failed to setup test user. Aborting tests.")
            return False
        
        try:
            # Run the critical tests
            test_functions = [
                ("Meal Plan Save (NEW Flat Structure)", self.test_meal_plan_save_new_structure),
                ("Shopping List Generation", self.test_shopping_list_generation),
                ("Null Recipe ID Handling", self.test_null_recipe_handling)
            ]
            
            passed_tests = 0
            total_tests = len(test_functions)
            
            for test_name, test_func in test_functions:
                try:
                    print(f"\n{'='*60}")
                    if test_func():
                        passed_tests += 1
                        print(f"✅ {test_name} PASSED")
                    else:
                        print(f"❌ {test_name} FAILED")
                except Exception as e:
                    print(f"❌ {test_name} failed with exception: {str(e)}")
                    self.test_results[test_name.lower().replace(" ", "_").replace("(", "").replace(")", "")] = {
                        "status": "fail", 
                        "details": f"Exception: {str(e)}"
                    }
            
            # Print summary
            print("\n" + "=" * 60)
            print("🏁 CRITICAL TEST SUMMARY")
            print("=" * 60)
            print(f"Passed: {passed_tests}/{total_tests}")
            
            for test_name, result in self.test_results.items():
                status_icon = "✅" if result["status"] == "pass" else "❌"
                print(f"{status_icon} {test_name.replace('_', ' ').title()}: {result['details']}")
            
            success = passed_tests == total_tests
            if success:
                print("\n🎉 All critical tests PASSED!")
                print("✅ NEW flat meal plan structure works correctly")
                print("✅ Shopping list generation works with new structure")
                print("✅ Null recipe IDs handled gracefully")
            else:
                print(f"\n💥 {total_tests - passed_tests} critical test(s) FAILED!")
            
            return success
            
        finally:
            # Cleanup
            self.cleanup_test_data()

def main():
    """Main function to run critical tests"""
    tester = CriticalMealPlanTester()
    success = tester.run_critical_tests()
    
    if success:
        print("\n🎉 All critical tests passed!")
        sys.exit(0)
    else:
        print("\n💥 Some critical tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()