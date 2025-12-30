#!/usr/bin/env python3
"""
Recipe Import Verification Tests for Weekly Meal Planner App
Tests the newly implemented recipes.json import feature
"""

import requests
import json
import subprocess
import sys
from datetime import datetime, timedelta
import uuid

# Configuration
BACKEND_URL = "https://recipe-compass-2.preview.emergentagent.com/api"
DB_NAME = "test_database"

class RecipeImportTester:
    def __init__(self):
        self.session_token = None
        self.user_id = None
        self.test_results = {}
        
    def setup_test_user(self):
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
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            return response
        except requests.exceptions.RequestException as e:
            print(f"❌ Request failed: {str(e)}")
            return None
    
    def test_health_check(self):
        """Test health check endpoint (no auth required)"""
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
    
    def test_recipe_import_verification(self):
        """Test recipe import verification - main focus"""
        print("\n📚 Testing Recipe Import Verification...")
        
        results = {}
        
        # Test 1: GET /api/recipes - should return 1042 recipes total
        print("Testing GET /api/recipes (total count verification)...")
        response = self.make_request("GET", "/recipes")
        
        if response and response.status_code == 200:
            recipes = response.json()
            if isinstance(recipes, list):
                total_count = len(recipes)
                print(f"📊 Total recipes found: {total_count}")
                
                if total_count == 1042:
                    print("✅ Recipe count verification passed (1042 recipes)")
                    results["total_count"] = {"status": "pass", "details": f"Found expected 1042 recipes (actual: {total_count})"}
                else:
                    print(f"❌ Recipe count mismatch: Expected 1042, got {total_count}")
                    results["total_count"] = {"status": "fail", "details": f"Expected 1042 recipes, got {total_count}"}
                
                # Analyze recipe sources
                mob_recipes = [r for r in recipes if not r.get("recipe_id", "").startswith("json_")]
                json_recipes = [r for r in recipes if r.get("recipe_id", "").startswith("json_")]
                
                print(f"📈 MOB-style recipes: {len(mob_recipes)}")
                print(f"📈 JSON-imported recipes: {len(json_recipes)}")
                
                if len(mob_recipes) == 20 and len(json_recipes) == 1022:
                    print("✅ Recipe source breakdown correct (20 MOB + 1022 JSON)")
                    results["source_breakdown"] = {"status": "pass", "details": f"Correct breakdown: {len(mob_recipes)} MOB + {len(json_recipes)} JSON"}
                else:
                    print(f"❌ Recipe source breakdown incorrect: {len(mob_recipes)} MOB + {len(json_recipes)} JSON")
                    results["source_breakdown"] = {"status": "fail", "details": f"Incorrect breakdown: {len(mob_recipes)} MOB + {len(json_recipes)} JSON"}
                
            else:
                print("❌ GET /api/recipes failed: Invalid response format")
                results["total_count"] = {"status": "fail", "details": "Invalid response format"}
                results["source_breakdown"] = {"status": "fail", "details": "Cannot analyze due to invalid response"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/recipes failed: Status {status_code}")
            results["total_count"] = {"status": "fail", "details": f"Status {status_code}"}
            results["source_breakdown"] = {"status": "fail", "details": f"Cannot analyze due to API failure"}
        
        # Test 2: GET /api/recipes/categories - verify expected categories
        print("\nTesting GET /api/recipes/categories...")
        response = self.make_request("GET", "/recipes/categories")
        
        if response and response.status_code == 200:
            categories_data = response.json()
            if "categories" in categories_data:
                categories = categories_data["categories"]
                expected_categories = ["Vegetarian", "Fish & Seafood", "Poultry", "Pork & Lamb", "Red Meat"]
                
                print(f"📋 Found categories: {categories}")
                
                # Check if all expected categories are present
                missing_categories = [cat for cat in expected_categories if cat not in categories]
                extra_categories = [cat for cat in categories if cat not in expected_categories]
                
                if not missing_categories and not extra_categories:
                    print("✅ Categories verification passed")
                    results["categories"] = {"status": "pass", "details": f"All expected categories present: {categories}"}
                elif not missing_categories:
                    print(f"✅ Categories verification passed (with extras: {extra_categories})")
                    results["categories"] = {"status": "pass", "details": f"Expected categories present, extras: {extra_categories}"}
                else:
                    print(f"❌ Categories verification failed: Missing {missing_categories}")
                    results["categories"] = {"status": "fail", "details": f"Missing categories: {missing_categories}"}
            else:
                print("❌ GET /api/recipes/categories failed: Invalid response format")
                results["categories"] = {"status": "fail", "details": "Invalid response format"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/recipes/categories failed: Status {status_code}")
            results["categories"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test 3: Recipe data structure verification
        print("\nTesting recipe data structure...")
        response = self.make_request("GET", "/recipes")
        if response and response.status_code == 200:
            recipes = response.json()
            if isinstance(recipes, list) and len(recipes) > 0:
                # Check first few recipes for required fields
                sample_recipe = recipes[0]
                required_fields = ["name", "description", "prep_time", "cook_time", "ingredients", "instructions", "image_url", "protein_per_serving"]
                
                missing_fields = [field for field in required_fields if field not in sample_recipe]
                
                if not missing_fields:
                    print("✅ Recipe data structure verification passed")
                    results["data_structure"] = {"status": "pass", "details": "All required fields present in recipes"}
                else:
                    print(f"❌ Recipe data structure verification failed: Missing fields {missing_fields}")
                    results["data_structure"] = {"status": "fail", "details": f"Missing fields: {missing_fields}"}
            else:
                results["data_structure"] = {"status": "fail", "details": "No recipes to verify structure"}
        else:
            results["data_structure"] = {"status": "fail", "details": "Cannot verify structure due to API failure"}
        
        # Test 4: Category filtering
        print("\nTesting category filtering...")
        response = self.make_request("GET", "/recipes", params={"category": "Poultry"})
        
        if response and response.status_code == 200:
            poultry_recipes = response.json()
            if isinstance(poultry_recipes, list):
                # Verify all returned recipes are actually Poultry category
                non_poultry = [r for r in poultry_recipes if r.get("category") != "Poultry"]
                
                if not non_poultry and len(poultry_recipes) > 0:
                    print(f"✅ Category filtering passed ({len(poultry_recipes)} Poultry recipes)")
                    results["category_filtering"] = {"status": "pass", "details": f"Filtering works correctly, {len(poultry_recipes)} Poultry recipes"}
                elif len(poultry_recipes) == 0:
                    print("❌ Category filtering failed: No Poultry recipes found")
                    results["category_filtering"] = {"status": "fail", "details": "No Poultry recipes found"}
                else:
                    print(f"❌ Category filtering failed: {len(non_poultry)} non-Poultry recipes in results")
                    results["category_filtering"] = {"status": "fail", "details": f"{len(non_poultry)} incorrect recipes in filtered results"}
            else:
                print("❌ Category filtering failed: Invalid response format")
                results["category_filtering"] = {"status": "fail", "details": "Invalid response format"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ Category filtering failed: Status {status_code}")
            results["category_filtering"] = {"status": "fail", "details": f"Status {status_code}"}
        
        self.test_results["recipe_import_verification"] = results
        return all(r["status"] == "pass" for r in results.values())
    
    def test_json_recipe_verification(self):
        """Test specific JSON-imported recipe verification"""
        print("\n🔍 Testing JSON Recipe Verification...")
        
        results = {}
        
        # Get all recipes and filter JSON ones
        response = self.make_request("GET", "/recipes")
        
        if response and response.status_code == 200:
            recipes = response.json()
            json_recipes = [r for r in recipes if r.get("recipe_id", "").startswith("json_")]
            
            if json_recipes:
                # Test a sample JSON recipe
                sample_json_recipe = json_recipes[0]
                
                print(f"📝 Testing JSON recipe: {sample_json_recipe.get('name', 'Unknown')}")
                
                # Verify JSON recipe has BBC Good Food image URL
                image_url = sample_json_recipe.get("image_url", "")
                if "images.immediate.co.uk" in image_url.lower() or "bbcgoodfood" in image_url.lower() or "bbc.co.uk" in image_url.lower():
                    print("✅ JSON recipe has BBC Good Food image URL")
                    results["bbc_image_url"] = {"status": "pass", "details": "JSON recipes have BBC Good Food image URLs"}
                else:
                    print(f"❌ JSON recipe image URL not from BBC: {image_url}")
                    results["bbc_image_url"] = {"status": "fail", "details": f"Image URL not from BBC: {image_url}"}
                
                # Verify JSON recipe has proper structure
                json_required_fields = ["name", "description", "prep_time", "cook_time", "servings", "ingredients", "instructions"]
                missing_fields = [field for field in json_required_fields if not sample_json_recipe.get(field)]
                
                if not missing_fields:
                    print("✅ JSON recipe structure verification passed")
                    results["json_structure"] = {"status": "pass", "details": "JSON recipes have proper structure"}
                else:
                    print(f"❌ JSON recipe missing fields: {missing_fields}")
                    results["json_structure"] = {"status": "fail", "details": f"Missing fields: {missing_fields}"}
                
                # Verify ingredients are properly structured
                ingredients = sample_json_recipe.get("ingredients", [])
                if isinstance(ingredients, list) and len(ingredients) > 0:
                    sample_ingredient = ingredients[0]
                    if isinstance(sample_ingredient, dict) and "name" in sample_ingredient:
                        print("✅ JSON recipe ingredients properly structured")
                        results["json_ingredients"] = {"status": "pass", "details": "Ingredients are properly structured"}
                    else:
                        print("❌ JSON recipe ingredients not properly structured")
                        results["json_ingredients"] = {"status": "fail", "details": "Ingredients not properly structured"}
                else:
                    print("❌ JSON recipe has no ingredients")
                    results["json_ingredients"] = {"status": "fail", "details": "No ingredients found"}
                
            else:
                print("❌ No JSON recipes found")
                results["bbc_image_url"] = {"status": "fail", "details": "No JSON recipes found"}
                results["json_structure"] = {"status": "fail", "details": "No JSON recipes found"}
                results["json_ingredients"] = {"status": "fail", "details": "No JSON recipes found"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ Cannot verify JSON recipes: Status {status_code}")
            results["bbc_image_url"] = {"status": "fail", "details": f"API failure: {status_code}"}
            results["json_structure"] = {"status": "fail", "details": f"API failure: {status_code}"}
            results["json_ingredients"] = {"status": "fail", "details": f"API failure: {status_code}"}
        
        self.test_results["json_recipe_verification"] = results
        return all(r["status"] == "pass" for r in results.values())
    
    def run_recipe_import_tests(self):
        """Run focused recipe import tests"""
        print("🚀 Starting Recipe Import Verification Tests")
        print("=" * 60)
        
        # Setup
        if not self.setup_test_user():
            print("❌ Failed to setup test user. Aborting tests.")
            return False
        
        try:
            # Run tests in order
            test_functions = [
                ("Health Check", self.test_health_check),
                ("Recipe Import Verification", self.test_recipe_import_verification),
                ("JSON Recipe Verification", self.test_json_recipe_verification)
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
            print("🏁 RECIPE IMPORT TEST SUMMARY")
            print("=" * 60)
            print(f"Passed: {passed_tests}/{total_tests}")
            
            for test_name, result in self.test_results.items():
                if isinstance(result, dict) and "status" in result:
                    status_icon = "✅" if result["status"] == "pass" else "❌" if result["status"] == "fail" else "⏭️"
                    print(f"{status_icon} {test_name.replace('_', ' ').title()}: {result['details']}")
                else:
                    # Handle nested results
                    print(f"\n📋 {test_name.replace('_', ' ').title()}:")
                    for sub_test, sub_result in result.items():
                        status_icon = "✅" if sub_result["status"] == "pass" else "❌" if sub_result["status"] == "fail" else "⏭️"
                        print(f"  {status_icon} {sub_test}: {sub_result['details']}")
            
            return passed_tests == total_tests
            
        finally:
            # Cleanup
            self.cleanup_test_data()

def main():
    """Main function to run recipe import tests"""
    tester = RecipeImportTester()
    success = tester.run_recipe_import_tests()
    
    if success:
        print("\n🎉 All recipe import tests passed!")
        sys.exit(0)
    else:
        print("\n💥 Some recipe import tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()