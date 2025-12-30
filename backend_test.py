#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Weekly Meal Planner App
Tests all backend endpoints for auth-less meal planner app
"""

import requests
import json
import sys
from datetime import datetime, timedelta
import uuid

# Configuration
BACKEND_URL = "https://recipe-compass-2.preview.emergentagent.com/api"

class MealPlannerAPITester:
    def __init__(self):
        self.test_results = {}
    def make_request(self, method, endpoint, data=None, params=None):
        """Make API request without authentication (auth-less app)"""
        url = f"{BACKEND_URL}{endpoint}"
        headers = {
            "Content-Type": "application/json"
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
        """Test authentication endpoints (auth-less app returns default user)"""
        print("\n🔐 Testing Authentication...")
        
        # Test /api/auth/me - should return default user without auth
        print("Testing GET /api/auth/me...")
        response = self.make_request("GET", "/auth/me")
        
        if response and response.status_code == 200:
            user_data = response.json()
            if "user_id" in user_data and user_data["user_id"] == "default_user":
                print("✅ GET /api/auth/me passed - returns default user")
                self.test_results["authentication"] = {"status": "pass", "details": "Auth endpoint returns default user correctly"}
                return True
            else:
                print(f"❌ GET /api/auth/me failed: Invalid user data - {user_data}")
                self.test_results["authentication"] = {"status": "fail", "details": "Invalid user data returned"}
                return False
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/auth/me failed: Status {status_code}")
            self.test_results["authentication"] = {"status": "fail", "details": f"Status {status_code}"}
            return False
    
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
    
    def test_pantry_items(self):
        """Test pantry items CRUD operations"""
        print("\n🥫 Testing Pantry Items CRUD...")
        
        results = {}
        
        # Test POST - Create pantry item
        print("Testing POST /api/pantry-items...")
        test_item = {
            "name": "Canned Beans",
            "quantity": "3 cans",
            "category": "pantry",
            "best_before_date": "2025-12-31"
        }
        
        response = self.make_request("POST", "/pantry-items", data=test_item)
        if response and response.status_code == 200:
            created_item = response.json()
            item_id = created_item.get("item_id")
            if item_id:
                print("✅ POST /api/pantry-items passed")
                results["create"] = {"status": "pass", "details": "Item created successfully"}
            else:
                print("❌ POST /api/pantry-items failed: No item_id returned")
                results["create"] = {"status": "fail", "details": "No item_id returned"}
                item_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/pantry-items failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            item_id = None
        
        # Test GET - List pantry items
        print("Testing GET /api/pantry-items...")
        response = self.make_request("GET", "/pantry-items")
        if response and response.status_code == 200:
            items = response.json()
            if isinstance(items, list) and len(items) > 0:
                print(f"✅ GET /api/pantry-items passed ({len(items)} items)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(items)} items"}
            else:
                print("❌ GET /api/pantry-items failed: No items returned")
                results["list"] = {"status": "fail", "details": "No items returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/pantry-items failed: Status {status_code}")
            results["list"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test PUT - Update pantry item (if we have an item_id)
        if item_id:
            print(f"Testing PUT /api/pantry-items/{item_id}...")
            update_data = {
                "name": "Canned Beans Updated",
                "quantity": "5 cans",
                "category": "pantry",
                "best_before_date": "2026-01-31"
            }
            response = self.make_request("PUT", f"/pantry-items/{item_id}", data=update_data)
            if response and response.status_code == 200:
                print("✅ PUT /api/pantry-items passed")
                results["update"] = {"status": "pass", "details": "Item updated successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ PUT /api/pantry-items failed: Status {status_code}")
                results["update"] = {"status": "fail", "details": f"Status {status_code}"}
            
            # Test DELETE - Delete pantry item
            print(f"Testing DELETE /api/pantry-items/{item_id}...")
            response = self.make_request("DELETE", f"/pantry-items/{item_id}")
            if response and response.status_code == 200:
                print("✅ DELETE /api/pantry-items passed")
                results["delete"] = {"status": "pass", "details": "Item deleted successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ DELETE /api/pantry-items failed: Status {status_code}")
                results["delete"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["update"] = {"status": "skip", "details": "Skipped due to create failure"}
            results["delete"] = {"status": "skip", "details": "Skipped due to create failure"}
        
        self.test_results["pantry_items"] = results
        return all(r["status"] in ["pass", "skip"] for r in results.values())
    
    def test_freezer_items(self):
        """Test freezer items CRUD operations"""
        print("\n🧊 Testing Freezer Items CRUD...")
        
        results = {}
        
        # Test POST - Create freezer item
        print("Testing POST /api/freezer-items...")
        test_item = {
            "name": "Frozen Chicken",
            "quantity": "1kg",
            "category": "frozen",
            "frozen_date": "2025-01-15"
        }
        
        response = self.make_request("POST", "/freezer-items", data=test_item)
        if response and response.status_code == 200:
            created_item = response.json()
            item_id = created_item.get("item_id")
            if item_id:
                print("✅ POST /api/freezer-items passed")
                results["create"] = {"status": "pass", "details": "Item created successfully"}
            else:
                print("❌ POST /api/freezer-items failed: No item_id returned")
                results["create"] = {"status": "fail", "details": "No item_id returned"}
                item_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/freezer-items failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            item_id = None
        
        # Test GET - List freezer items
        print("Testing GET /api/freezer-items...")
        response = self.make_request("GET", "/freezer-items")
        if response and response.status_code == 200:
            items = response.json()
            if isinstance(items, list) and len(items) > 0:
                print(f"✅ GET /api/freezer-items passed ({len(items)} items)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(items)} items"}
            else:
                print("❌ GET /api/freezer-items failed: No items returned")
                results["list"] = {"status": "fail", "details": "No items returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/freezer-items failed: Status {status_code}")
            results["list"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test PUT - Update freezer item (if we have an item_id)
        if item_id:
            print(f"Testing PUT /api/freezer-items/{item_id}...")
            update_data = {
                "name": "Frozen Chicken Updated",
                "quantity": "2kg",
                "category": "frozen",
                "frozen_date": "2025-01-20"
            }
            response = self.make_request("PUT", f"/freezer-items/{item_id}", data=update_data)
            if response and response.status_code == 200:
                print("✅ PUT /api/freezer-items passed")
                results["update"] = {"status": "pass", "details": "Item updated successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ PUT /api/freezer-items failed: Status {status_code}")
                results["update"] = {"status": "fail", "details": f"Status {status_code}"}
            
            # Test DELETE - Delete freezer item
            print(f"Testing DELETE /api/freezer-items/{item_id}...")
            response = self.make_request("DELETE", f"/freezer-items/{item_id}")
            if response and response.status_code == 200:
                print("✅ DELETE /api/freezer-items passed")
                results["delete"] = {"status": "pass", "details": "Item deleted successfully"}
            else:
                status_code = response.status_code if response else "No response"
                print(f"❌ DELETE /api/freezer-items failed: Status {status_code}")
                results["delete"] = {"status": "fail", "details": f"Status {status_code}"}
        else:
            results["update"] = {"status": "skip", "details": "Skipped due to create failure"}
            results["delete"] = {"status": "skip", "details": "Skipped due to create failure"}
        
        self.test_results["freezer_items"] = results
        return all(r["status"] in ["pass", "skip"] for r in results.values())
    
    def test_recipes(self):
        """Test recipe management endpoints"""
        print("\n🍳 Testing Recipe Management...")
        
        results = {}
        
        # Test GET - List recipes (should include 1022+ pre-populated recipes)
        print("Testing GET /api/recipes...")
        response = self.make_request("GET", "/recipes")
        if response and response.status_code == 200:
            recipes = response.json()
            if isinstance(recipes, list) and len(recipes) >= 1022:
                print(f"✅ GET /api/recipes passed ({len(recipes)} recipes, expected 1022+)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(recipes)} recipes (1022+ expected)"}
                # Store a recipe ID for later tests
                recipe_id_for_get = recipes[0].get("recipe_id")
            elif isinstance(recipes, list) and len(recipes) > 0:
                print(f"⚠️ GET /api/recipes passed but only {len(recipes)} recipes (expected 1022+)")
                results["list"] = {"status": "pass", "details": f"Retrieved {len(recipes)} recipes (fewer than expected 1022+)"}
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
        week_start = "2024-12-30"  # Date from review request
        test_meal_plan = {
            "week_start_date": week_start,
            "meals": {
                "monday": recipe_id,
                "tuesday": recipe_id,
                "wednesday": None,
                "thursday": None,
                "friday": None,
                "saturday": None,
                "sunday": None
            }
        }
        
        response = self.make_request("POST", "/meal-plans", data=test_meal_plan)
        if response and response.status_code == 200:
            created_plan = response.json()
            plan_data = created_plan.get("plan")
            plan_id = plan_data.get("plan_id") if plan_data else None
            if plan_id:
                print("✅ POST /api/meal-plans passed")
                results["create"] = {"status": "pass", "details": "Meal plan created successfully"}
            else:
                print("✅ POST /api/meal-plans passed (no plan_id but successful)")
                results["create"] = {"status": "pass", "details": "Meal plan created successfully"}
                plan_id = None
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ POST /api/meal-plans failed: Status {status_code}")
            results["create"] = {"status": "fail", "details": f"Status {status_code}"}
            plan_id = None
        
        # Test GET - Get meal plans for specific week (as mentioned in review request)
        print(f"Testing GET /api/meal-plans?week_start_date={week_start}...")
        response = self.make_request("GET", "/meal-plans", params={"week_start_date": week_start})
        if response and response.status_code == 200:
            plans = response.json()
            if isinstance(plans, list) and len(plans) > 0:
                print(f"✅ GET /api/meal-plans passed ({len(plans)} plans)")
                results["get"] = {"status": "pass", "details": f"Retrieved {len(plans)} meal plans for week {week_start}"}
            else:
                print("❌ GET /api/meal-plans failed: No plans returned")
                results["get"] = {"status": "fail", "details": "No plans returned"}
        else:
            status_code = response.status_code if response else "No response"
            print(f"❌ GET /api/meal-plans failed: Status {status_code}")
            results["get"] = {"status": "fail", "details": f"Status {status_code}"}
        
        # Test DELETE meal plan (if we have a plan_id)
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
            results["delete"] = {"status": "skip", "details": "Skipped - no plan_id available"}
        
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
        week_start = "2024-12-30"  # Date from review request
        
        # Create meal plan
        meal_plan = {
            "week_start_date": week_start,
            "meals": {
                "monday": recipe_id,
                "tuesday": recipe_id,
                "wednesday": None,
                "thursday": None,
                "friday": None,
                "saturday": None,
                "sunday": None
            }
        }
        
        response = self.make_request("POST", "/meal-plans", data=meal_plan)
        if not (response and response.status_code == 200):
            print("❌ Cannot test shopping list: Failed to create meal plan")
            self.test_results["shopping_list"] = {"status": "fail", "details": "Failed to create meal plan"}
            return False
        
        # Test shopping list generation with specific date from review request
        print(f"Testing POST /api/shopping-list/generate with week_start_date={week_start}...")
        response = self.make_request("POST", "/shopping-list/generate", data={"week_start_date": week_start})
        
        if response and response.status_code == 200:
            shopping_data = response.json()
            if "items" in shopping_data and isinstance(shopping_data["items"], list):
                items_count = len(shopping_data["items"])
                print(f"✅ Shopping list generation passed ({items_count} items)")
                
                # Verify aggregated ingredients with quantities
                items = shopping_data["items"]
                has_aggregated_quantities = False
                for item in items:
                    if "quantity" in item and item["quantity"]:
                        has_aggregated_quantities = True
                        break
                
                if has_aggregated_quantities:
                    print("✅ Shopping list contains aggregated ingredients with quantities")
                    self.test_results["shopping_list"] = {
                        "status": "pass", 
                        "details": f"Generated shopping list with {items_count} aggregated items with quantities"
                    }
                else:
                    print("⚠️ Shopping list generated but no quantities found")
                    self.test_results["shopping_list"] = {
                        "status": "pass", 
                        "details": f"Generated shopping list with {items_count} items (no quantities)"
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
    
    def test_shopping_list_aggregation(self):
        """Test shopping list ingredient aggregation feature"""
        print("\n🧮 Testing Shopping List Aggregation...")
        
        results = {}
        
        # Create test recipes with overlapping ingredients for aggregation testing
        print("Creating test recipes with overlapping ingredients...")
        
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
            response = self.make_request("POST", "/recipes", data=recipe)
            if response and response.status_code == 200:
                recipe_data = response.json()
                recipe_ids.append(recipe_data["recipe_id"])
                print(f"✅ Created test recipe {i}: {recipe['name']}")
            else:
                print(f"❌ Failed to create test recipe {i}")
                results["recipe_creation"] = {"status": "fail", "details": f"Failed to create recipe {i}"}
                self.test_results["shopping_list_aggregation"] = results
                return False
        
        if len(recipe_ids) != 3:
            print("❌ Failed to create all test recipes")
            results["recipe_creation"] = {"status": "fail", "details": "Could not create all test recipes"}
            self.test_results["shopping_list_aggregation"] = results
            return False
        
        results["recipe_creation"] = {"status": "pass", "details": "Created 3 test recipes successfully"}
        
        # Create meal plan with multiple recipes for different days
        week_start = "2025-02-03"  # Different week to avoid conflicts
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
        
        print("Creating meal plan with multiple recipes...")
        response = self.make_request("POST", "/meal-plans", data=meal_plan)
        if not (response and response.status_code == 200):
            print("❌ Failed to create meal plan for aggregation test")
            results["meal_plan_creation"] = {"status": "fail", "details": "Failed to create meal plan"}
            self.test_results["shopping_list_aggregation"] = results
            return False
        
        results["meal_plan_creation"] = {"status": "pass", "details": "Created meal plan successfully"}
        
        # Generate shopping list and test aggregation
        print("Generating shopping list and testing aggregation...")
        response = self.make_request("POST", "/shopping-list/generate", data={"week_start_date": week_start})
        
        if not (response and response.status_code == 200):
            status_code = response.status_code if response else "No response"
            print(f"❌ Shopping list generation failed: Status {status_code}")
            results["generation"] = {"status": "fail", "details": f"Status {status_code}"}
            self.test_results["shopping_list_aggregation"] = results
            return False
        
        shopping_data = response.json()
        if "items" not in shopping_data or not isinstance(shopping_data["items"], list):
            print("❌ Invalid shopping list response format")
            results["generation"] = {"status": "fail", "details": "Invalid response format"}
            self.test_results["shopping_list_aggregation"] = results
            return False
        
        items = shopping_data["items"]
        print(f"Generated shopping list with {len(items)} items")
        
        # Test aggregation logic
        aggregation_tests = []
        
        # Find olive oil in the shopping list
        olive_oil_item = None
        for item in items:
            if "olive oil" in item.get("name", "").lower():
                olive_oil_item = item
                break
        
        if olive_oil_item:
            quantity = olive_oil_item.get("quantity", "")
            print(f"Olive oil quantity: {quantity}")
            
            # Expected: 2 tbsp + 3 tbsp + 1 tbsp = 6 tbsp
            if "6" in quantity and "tbsp" in quantity:
                aggregation_tests.append({"test": "olive_oil_aggregation", "status": "pass", "details": f"Correctly aggregated olive oil: {quantity}"})
                print("✅ Olive oil aggregation correct")
            else:
                aggregation_tests.append({"test": "olive_oil_aggregation", "status": "fail", "details": f"Incorrect olive oil aggregation: {quantity} (expected ~6 tbsp)"})
                print(f"❌ Olive oil aggregation incorrect: {quantity}")
        else:
            aggregation_tests.append({"test": "olive_oil_aggregation", "status": "fail", "details": "Olive oil not found in shopping list"})
            print("❌ Olive oil not found in shopping list")
        
        # Find garlic in the shopping list
        garlic_item = None
        for item in items:
            if "garlic" in item.get("name", "").lower():
                garlic_item = item
                break
        
        if garlic_item:
            quantity = garlic_item.get("quantity", "")
            print(f"Garlic quantity: {quantity}")
            
            # Expected: 2 cloves + 3 cloves = 5 cloves
            if "5" in quantity and "clove" in quantity:
                aggregation_tests.append({"test": "garlic_aggregation", "status": "pass", "details": f"Correctly aggregated garlic: {quantity}"})
                print("✅ Garlic aggregation correct")
            else:
                aggregation_tests.append({"test": "garlic_aggregation", "status": "fail", "details": f"Incorrect garlic aggregation: {quantity} (expected ~5 cloves)"})
                print(f"❌ Garlic aggregation incorrect: {quantity}")
        else:
            aggregation_tests.append({"test": "garlic_aggregation", "status": "fail", "details": "Garlic not found in shopping list"})
            print("❌ Garlic not found in shopping list")
        
        # Find tuna in the shopping list
        tuna_item = None
        for item in items:
            if "tuna" in item.get("name", "").lower():
                tuna_item = item
                break
        
        if tuna_item:
            quantity = tuna_item.get("quantity", "")
            print(f"Tuna quantity: {quantity}")
            
            # Expected: 1 tin + 4 tins = 5 tins (should normalize "tin" and "tins")
            if "5" in quantity and "tin" in quantity:
                aggregation_tests.append({"test": "tuna_aggregation", "status": "pass", "details": f"Correctly aggregated tuna: {quantity}"})
                print("✅ Tuna aggregation correct")
            else:
                aggregation_tests.append({"test": "tuna_aggregation", "status": "fail", "details": f"Incorrect tuna aggregation: {quantity} (expected ~5 tins)"})
                print(f"❌ Tuna aggregation incorrect: {quantity}")
        else:
            aggregation_tests.append({"test": "tuna_aggregation", "status": "fail", "details": "Tuna not found in shopping list"})
            print("❌ Tuna not found in shopping list")
        
        # Test response structure
        structure_valid = True
        structure_issues = []
        
        for item in items:
            if not isinstance(item, dict):
                structure_valid = False
                structure_issues.append("Item is not a dictionary")
                continue
                
            required_fields = ["name", "quantity", "category"]
            for field in required_fields:
                if field not in item:
                    structure_valid = False
                    structure_issues.append(f"Missing field: {field}")
        
        if structure_valid:
            aggregation_tests.append({"test": "response_structure", "status": "pass", "details": "All items have required fields (name, quantity, category)"})
            print("✅ Response structure valid")
        else:
            aggregation_tests.append({"test": "response_structure", "status": "fail", "details": f"Structure issues: {', '.join(structure_issues)}"})
            print(f"❌ Response structure invalid: {', '.join(structure_issues)}")
        
        # Check for proper formatting (no "+" signs in quantities)
        formatting_valid = True
        for item in items:
            quantity = item.get("quantity", "")
            if "+" in quantity:
                formatting_valid = False
                print(f"❌ Found unformatted quantity: {quantity} for {item.get('name')}")
                break
        
        if formatting_valid:
            aggregation_tests.append({"test": "quantity_formatting", "status": "pass", "details": "No raw addition signs found in quantities"})
            print("✅ Quantity formatting correct")
        else:
            aggregation_tests.append({"test": "quantity_formatting", "status": "fail", "details": "Found raw addition signs in quantities"})
        
        # Clean up test recipes
        print("Cleaning up test recipes...")
        for recipe_id in recipe_ids:
            self.make_request("DELETE", f"/recipes/{recipe_id}")
        
        # Compile results
        results["aggregation_tests"] = aggregation_tests
        results["generation"] = {"status": "pass", "details": f"Generated shopping list with {len(items)} items"}
        
        # Determine overall success
        all_passed = all(test["status"] == "pass" for test in aggregation_tests)
        if all_passed:
            print("✅ All aggregation tests passed")
            results["overall"] = {"status": "pass", "details": "All aggregation functionality working correctly"}
        else:
            failed_tests = [test["test"] for test in aggregation_tests if test["status"] == "fail"]
            print(f"❌ Some aggregation tests failed: {', '.join(failed_tests)}")
            results["overall"] = {"status": "fail", "details": f"Failed tests: {', '.join(failed_tests)}"}
        
        self.test_results["shopping_list_aggregation"] = results
        return all_passed
    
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
                ("Shopping List Generation", self.test_shopping_list),
                ("Shopping List Aggregation", self.test_shopping_list_aggregation)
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
                        if isinstance(sub_result, dict) and "status" in sub_result:
                            status_icon = "✅" if sub_result["status"] == "pass" else "❌" if sub_result["status"] == "fail" else "⏭️"
                            print(f"  {status_icon} {sub_test}: {sub_result['details']}")
                        elif isinstance(sub_result, list):
                            # Handle list of test results (like aggregation_tests)
                            print(f"  📋 {sub_test}:")
                            for test_item in sub_result:
                                if isinstance(test_item, dict) and "status" in test_item:
                                    status_icon = "✅" if test_item["status"] == "pass" else "❌" if test_item["status"] == "fail" else "⏭️"
                                    test_name_display = test_item.get("test", "unknown").replace("_", " ").title()
                                    print(f"    {status_icon} {test_name_display}: {test_item['details']}")
                        else:
                            print(f"  ℹ️ {sub_test}: {sub_result}")
            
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