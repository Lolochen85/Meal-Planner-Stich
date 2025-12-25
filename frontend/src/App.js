import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom';
import './App.css';

// REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

// Auth Callback Component
function AuthCallback() {
  const navigate = useNavigate();
  const location = useLocation();
  const hasProcessed = React.useRef(false);

  useEffect(() => {
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const processSession = async () => {
      try {
        const hash = location.hash;
        const params = new URLSearchParams(hash.substring(1));
        const sessionId = params.get('session_id');

        if (!sessionId) {
          navigate('/login');
          return;
        }

        const response = await fetch(`${BACKEND_URL}/api/auth/session`, {
          method: 'POST',
          credentials: 'include',
          headers: { 'X-Session-ID': sessionId }
        });

        if (!response.ok) throw new Error('Auth failed');

        const user = await response.json();
        navigate('/dashboard', { state: { user }, replace: true });
      } catch (error) {
        console.error('Auth error:', error);
        navigate('/login');
      }
    };

    processSession();
  }, [navigate, location]);

  return (
    <div className="auth-loading">
      <div className="spinner"></div>
      <p>Completing sign in...</p>
    </div>
  );
}

// Protected Route
function ProtectedRoute({ children }) {
  const [isAuthenticated, setIsAuthenticated] = useState(null);
  const [user, setUser] = useState(null);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (location.state?.user) {
      setUser(location.state.user);
      setIsAuthenticated(true);
      return;
    }

    const checkAuth = async () => {
      try {
        const response = await fetch(`${BACKEND_URL}/api/auth/me`, {
          credentials: 'include'
        });
        if (!response.ok) throw new Error('Not authenticated');
        const userData = await response.json();
        setUser(userData);
        setIsAuthenticated(true);
      } catch (error) {
        setIsAuthenticated(false);
        navigate('/login');
      }
    };

    checkAuth();
  }, [navigate, location]);

  if (isAuthenticated === null) {
    return (
      <div className="auth-loading">
        <div className="spinner"></div>
      </div>
    );
  }

  return isAuthenticated ? React.cloneElement(children, { user }) : null;
}

// Login Page
function LoginPage() {
  const handleGoogleLogin = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + '/dashboard';
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  return (
    <div className="login-page">
      <div className="login-container">
        <div className="login-header">
          <h1 className="brand-display">Meal Planner</h1>
          <p className="login-subtitle">Plan your weekly meals, reduce waste, shop smarter</p>
        </div>
        
        <div className="login-card">
          <h2 className="heading-3">Welcome Back</h2>
          <p className="body-medium" style={{ color: 'var(--text-secondary)', marginBottom: '32px' }}>Sign in to access your meal plans and recipes</p>
          
          <button onClick={handleGoogleLogin} className="btn-primary" style={{ width: '100%' }}>
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" style={{ marginRight: '8px' }}>
              <path d="M19.6 10.227c0-.709-.064-1.39-.182-2.045H10v3.868h5.382a4.6 4.6 0 01-1.996 3.018v2.51h3.232c1.891-1.742 2.982-4.305 2.982-7.351z" fill="#4285F4"/>
              <path d="M10 20c2.7 0 4.964-.895 6.618-2.423l-3.232-2.509c-.895.6-2.04.955-3.386.955-2.605 0-4.81-1.76-5.595-4.123H1.064v2.59A9.996 9.996 0 0010 20z" fill="#34A853"/>
              <path d="M4.405 11.9c-.2-.6-.314-1.24-.314-1.9 0-.66.114-1.3.314-1.9V5.51H1.064A9.996 9.996 0 000 10c0 1.614.386 3.14 1.064 4.49l3.34-2.59z" fill="#FBBC05"/>
              <path d="M10 3.977c1.468 0 2.786.505 3.823 1.496l2.868-2.868C14.959.99 12.695 0 10 0 6.09 0 2.71 2.24 1.064 5.51l3.34 2.59C5.19 5.736 7.395 3.977 10 3.977z" fill="#EA4335"/>
            </svg>
            Continue with Google
          </button>
        </div>
      </div>
    </div>
  );
}

// Dashboard/Main App
function Dashboard({ user }) {
  const [activeTab, setActiveTab] = useState('planner');
  const [fridgeItems, setFridgeItems] = useState([]);
  const [recipes, setRecipes] = useState([]);
  const [mealPlan, setMealPlan] = useState(null);
  const [shoppingList, setShoppingList] = useState([]);
  const [aiSuggestions, setAiSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  // Get current week start date (Monday)
  const getWeekStartDate = () => {
    const today = new Date();
    const day = today.getDay();
    const diff = today.getDate() - day + (day === 0 ? -6 : 1);
    const monday = new Date(today.setDate(diff));
    return monday.toISOString().split('T')[0];
  };

  const [currentWeekStart, setCurrentWeekStart] = useState(getWeekStartDate());

  // Fetch data
  useEffect(() => {
    if (activeTab === 'fridge') fetchFridgeItems();
    else if (activeTab === 'recipes') fetchRecipes();
    else if (activeTab === 'planner') fetchMealPlan();
    else if (activeTab === 'shopping') generateShoppingList();
  }, [activeTab]);

  const fetchFridgeItems = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/fridge-items`, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        setFridgeItems(data);
      }
    } catch (error) {
      console.error('Error fetching fridge items:', error);
    }
  };

  const fetchRecipes = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/recipes`, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        setRecipes(data);
      }
    } catch (error) {
      console.error('Error fetching recipes:', error);
    }
  };

  const fetchMealPlan = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/meal-plans?week_start_date=${currentWeekStart}`, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        if (data.length > 0) {
          setMealPlan(data[0]);
        } else {
          // Initialize empty meal plan
          const emptyPlan = {
            week_start_date: currentWeekStart,
            meals: {
              monday: { breakfast: null, lunch: null, dinner: null },
              tuesday: { breakfast: null, lunch: null, dinner: null },
              wednesday: { breakfast: null, lunch: null, dinner: null },
              thursday: { breakfast: null, lunch: null, dinner: null },
              friday: { breakfast: null, lunch: null, dinner: null },
              saturday: { breakfast: null, lunch: null, dinner: null },
              sunday: { breakfast: null, lunch: null, dinner: null }
            }
          };
          setMealPlan(emptyPlan);
        }
      }
    } catch (error) {
      console.error('Error fetching meal plan:', error);
    }
  };

  const generateShoppingList = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/shopping-list/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ week_start_date: currentWeekStart })
      });
      if (response.ok) {
        const data = await response.json();
        setShoppingList(data.items);
      } else {
        const error = await response.json();
        alert(error.detail || 'Error generating shopping list');
      }
    } catch (error) {
      console.error('Error generating shopping list:', error);
      alert('Error generating shopping list');
    }
    setLoading(false);
  };

  const getAISuggestions = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/recipes/ai-suggestions`, {
        method: 'POST',
        credentials: 'include'
      });
      if (response.ok) {
        const data = await response.json();
        setAiSuggestions(data.suggestions);
      } else {
        const error = await response.json();
        alert(error.detail || 'Error getting AI suggestions');
      }
    } catch (error) {
      console.error('Error getting AI suggestions:', error);
      alert('Error getting AI suggestions');
    }
    setLoading(false);
  };

  const addFridgeItem = async (item) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/fridge-items`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(item)
      });
      if (response.ok) {
        fetchFridgeItems();
      }
    } catch (error) {
      console.error('Error adding fridge item:', error);
    }
  };

  const deleteFridgeItem = async (itemId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/fridge-items/${itemId}`, {
        method: 'DELETE',
        credentials: 'include'
      });
      if (response.ok) {
        fetchFridgeItems();
      }
    } catch (error) {
      console.error('Error deleting fridge item:', error);
    }
  };

  const saveMealPlan = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/meal-plans`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(mealPlan)
      });
      if (response.ok) {
        alert('Meal plan saved successfully!');
      }
    } catch (error) {
      console.error('Error saving meal plan:', error);
    }
  };

  const updateMealPlanRecipe = (day, mealType, recipeId) => {
    setMealPlan(prev => ({
      ...prev,
      meals: {
        ...prev.meals,
        [day]: {
          ...prev.meals[day],
          [mealType]: recipeId
        }
      }
    }));
  };

  const handleLogout = async () => {
    try {
      await fetch(`${BACKEND_URL}/api/auth/logout`, {
        method: 'POST',
        credentials: 'include'
      });
      navigate('/login');
    } catch (error) {
      console.error('Logout error:', error);
    }
  };

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="dashboard-header">
        <div className="header-content">
          <h1 className="heading-2">Meal Planner</h1>
          <div className="header-right">
            <span className="body-medium">{user?.name}</span>
            <button onClick={handleLogout} className="btn-secondary">Logout</button>
          </div>
        </div>
      </header>

      {/* Navigation Tabs */}
      <nav className="dashboard-nav">
        <button
          className={`nav-tab ${activeTab === 'planner' ? 'active' : ''}`}
          onClick={() => setActiveTab('planner')}
        >
          Meal Planner
        </button>
        <button
          className={`nav-tab ${activeTab === 'recipes' ? 'active' : ''}`}
          onClick={() => setActiveTab('recipes')}
        >
          Recipes
        </button>
        <button
          className={`nav-tab ${activeTab === 'fridge' ? 'active' : ''}`}
          onClick={() => setActiveTab('fridge')}
        >
          Fridge Inventory
        </button>
        <button
          className={`nav-tab ${activeTab === 'shopping' ? 'active' : ''}`}
          onClick={() => setActiveTab('shopping')}
        >
          Shopping List
        </button>
      </nav>

      {/* Content */}
      <main className="dashboard-content">
        {activeTab === 'planner' && (
          <MealPlannerTab
            mealPlan={mealPlan}
            recipes={recipes}
            updateMealPlanRecipe={updateMealPlanRecipe}
            saveMealPlan={saveMealPlan}
            currentWeekStart={currentWeekStart}
          />
        )}
        {activeTab === 'recipes' && (
          <RecipesTab
            recipes={recipes}
            aiSuggestions={aiSuggestions}
            getAISuggestions={getAISuggestions}
            loading={loading}
            fetchRecipes={fetchRecipes}
          />
        )}
        {activeTab === 'fridge' && (
          <FridgeTab
            fridgeItems={fridgeItems}
            addFridgeItem={addFridgeItem}
            deleteFridgeItem={deleteFridgeItem}
          />
        )}
        {activeTab === 'shopping' && (
          <ShoppingListTab
            shoppingList={shoppingList}
            loading={loading}
            generateShoppingList={generateShoppingList}
          />
        )}
      </main>
    </div>
  );
}

// Meal Planner Tab
function MealPlannerTab({ mealPlan, recipes, updateMealPlanRecipe, saveMealPlan, currentWeekStart }) {
  const [selectedDay, setSelectedDay] = useState('monday');
  const [selectedMeal, setSelectedMeal] = useState(null);
  const [showRecipeSelector, setShowRecipeSelector] = useState(false);

  const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
  const mealTypes = ['breakfast', 'lunch', 'dinner'];

  const openRecipeSelector = (day, meal) => {
    setSelectedDay(day);
    setSelectedMeal(meal);
    setShowRecipeSelector(true);
  };

  const selectRecipe = (recipeId) => {
    updateMealPlanRecipe(selectedDay, selectedMeal, recipeId);
    setShowRecipeSelector(false);
  };

  const getRecipeName = (recipeId) => {
    if (!recipeId) return 'Not planned';
    const recipe = recipes.find(r => r.recipe_id === recipeId);
    return recipe ? recipe.name : 'Unknown recipe';
  };

  if (!mealPlan) return <div className="loading">Loading meal plan...</div>;

  return (
    <div className="meal-planner-content">
      <div className="planner-header">
        <h2 className="heading-3">Weekly Meal Planner</h2>
        <div className="week-info">
          <span className="body-medium">Week of {new Date(currentWeekStart).toLocaleDateString()}</span>
          <button onClick={saveMealPlan} className="btn-primary">Save Plan</button>
        </div>
      </div>

      <div className="meal-grid">
        {days.map(day => (
          <div key={day} className="day-card">
            <h3 className="heading-4 day-title">{day.charAt(0).toUpperCase() + day.slice(1)}</h3>
            {mealTypes.map(mealType => (
              <div key={mealType} className="meal-slot">
                <div className="meal-label">{mealType.charAt(0).toUpperCase() + mealType.slice(1)}</div>
                <div
                  className="meal-recipe"
                  onClick={() => openRecipeSelector(day, mealType)}
                >
                  {getRecipeName(mealPlan.meals[day][mealType])}
                </div>
              </div>
            ))}
          </div>
        ))}
      </div>

      {showRecipeSelector && (
        <div className="modal-overlay" onClick={() => setShowRecipeSelector(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="heading-3">Select Recipe for {selectedDay} - {selectedMeal}</h3>
              <button className="close-btn" onClick={() => setShowRecipeSelector(false)}>×</button>
            </div>
            <div className="recipe-selector-list">
              <div className="recipe-selector-item" onClick={() => selectRecipe(null)}>
                <div className="recipe-name">No Recipe</div>
              </div>
              {recipes.map(recipe => (
                <div key={recipe.recipe_id} className="recipe-selector-item" onClick={() => selectRecipe(recipe.recipe_id)}>
                  <div className="recipe-name">{recipe.name}</div>
                  <div className="recipe-meta">{recipe.cuisine} • {recipe.prep_time} prep • {recipe.cook_time} cook</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Recipes Tab
function RecipesTab({ recipes, aiSuggestions, getAISuggestions, loading, fetchRecipes }) {
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [showAddRecipe, setShowAddRecipe] = useState(false);
  const [showAISuggestions, setShowAISuggestions] = useState(false);

  const openRecipeDetails = (recipe) => {
    setSelectedRecipe(recipe);
  };

  const handleGetSuggestions = async () => {
    await getAISuggestions();
    setShowAISuggestions(true);
  };

  const saveAISuggestion = async (suggestion) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/recipes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(suggestion)
      });
      if (response.ok) {
        alert('Recipe saved!');
        fetchRecipes();
        setShowAISuggestions(false);
      }
    } catch (error) {
      console.error('Error saving recipe:', error);
    }
  };

  return (
    <div className="recipes-content">
      <div className="recipes-header">
        <h2 className="heading-3">Recipes</h2>
        <div style={{ display: 'flex', gap: '16px' }}>
          <button onClick={handleGetSuggestions} className="btn-secondary" disabled={loading}>
            {loading ? 'Loading...' : 'AI Suggestions'}
          </button>
          <button onClick={() => setShowAddRecipe(true)} className="btn-primary">Add Recipe</button>
        </div>
      </div>

      <div className="recipes-grid">
        {recipes.map(recipe => (
          <div key={recipe.recipe_id} className="recipe-card" onClick={() => openRecipeDetails(recipe)}>
            <div className="recipe-card-header">
              <h3 className="heading-4">{recipe.name}</h3>
              {recipe.is_user_created && <span className="badge">Custom</span>}
            </div>
            <p className="body-small">{recipe.description}</p>
            <div className="recipe-meta">
              <span>{recipe.cuisine}</span>
              <span>•</span>
              <span>{recipe.servings} servings</span>
            </div>
            <div className="recipe-meta">
              <span>⏱️ {recipe.prep_time} prep</span>
              <span>•</span>
              <span>🍳 {recipe.cook_time} cook</span>
            </div>
          </div>
        ))}
      </div>

      {selectedRecipe && (
        <RecipeDetailsModal recipe={selectedRecipe} onClose={() => setSelectedRecipe(null)} />
      )}

      {showAISuggestions && aiSuggestions.length > 0 && (
        <div className="modal-overlay" onClick={() => setShowAISuggestions(false)}>
          <div className="modal-content modal-large" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="heading-3">AI Recipe Suggestions</h3>
              <button className="close-btn" onClick={() => setShowAISuggestions(false)}>×</button>
            </div>
            <div className="ai-suggestions-grid">
              {aiSuggestions.map((suggestion, idx) => (
                <div key={idx} className="recipe-card">
                  <h4 className="heading-4">{suggestion.name}</h4>
                  <p className="body-small">{suggestion.description}</p>
                  <div className="recipe-meta">
                    <span>{suggestion.cuisine}</span>
                    <span>•</span>
                    <span>{suggestion.servings} servings</span>
                  </div>
                  <button onClick={() => saveAISuggestion(suggestion)} className="btn-primary" style={{ marginTop: '16px', width: '100%' }}>
                    Save Recipe
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {showAddRecipe && (
        <AddRecipeModal onClose={() => setShowAddRecipe(false)} onSuccess={fetchRecipes} />
      )}
    </div>
  );
}

// Recipe Details Modal
function RecipeDetailsModal({ recipe, onClose }) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-large" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3 className="heading-3">{recipe.name}</h3>
          <button className="close-btn" onClick={onClose}>×</button>
        </div>
        <div className="recipe-details">
          <p className="body-medium">{recipe.description}</p>
          <div className="recipe-info-grid">
            <div className="info-item">
              <span className="label">Cuisine:</span>
              <span>{recipe.cuisine}</span>
            </div>
            <div className="info-item">
              <span className="label">Servings:</span>
              <span>{recipe.servings}</span>
            </div>
            <div className="info-item">
              <span className="label">Prep Time:</span>
              <span>{recipe.prep_time}</span>
            </div>
            <div className="info-item">
              <span className="label">Cook Time:</span>
              <span>{recipe.cook_time}</span>
            </div>
          </div>

          <div className="recipe-section">
            <h4 className="heading-4">Ingredients</h4>
            <ul className="ingredients-list">
              {recipe.ingredients.map((ing, idx) => (
                <li key={idx}>
                  <span className="ingredient-quantity">{ing.quantity}</span>
                  <span className="ingredient-name">{ing.name}</span>
                  <span className="ingredient-category">({ing.category})</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="recipe-section">
            <h4 className="heading-4">Instructions</h4>
            <ol className="instructions-list">
              {recipe.instructions.map((step, idx) => (
                <li key={idx}>{step}</li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
}

// Add Recipe Modal
function AddRecipeModal({ onClose, onSuccess }) {
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    prep_time: '',
    cook_time: '',
    servings: 1,
    cuisine: '',
    ingredients: [{ name: '', quantity: '', category: 'other' }],
    instructions: ['']
  });

  const addIngredient = () => {
    setFormData(prev => ({
      ...prev,
      ingredients: [...prev.ingredients, { name: '', quantity: '', category: 'other' }]
    }));
  };

  const updateIngredient = (idx, field, value) => {
    const newIngredients = [...formData.ingredients];
    newIngredients[idx][field] = value;
    setFormData(prev => ({ ...prev, ingredients: newIngredients }));
  };

  const addInstruction = () => {
    setFormData(prev => ({
      ...prev,
      instructions: [...prev.instructions, '']
    }));
  };

  const updateInstruction = (idx, value) => {
    const newInstructions = [...formData.instructions];
    newInstructions[idx] = value;
    setFormData(prev => ({ ...prev, instructions: newInstructions }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const response = await fetch(`${BACKEND_URL}/api/recipes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(formData)
      });
      if (response.ok) {
        onSuccess();
        onClose();
      }
    } catch (error) {
      console.error('Error creating recipe:', error);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-large" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3 className="heading-3">Add Custom Recipe</h3>
          <button className="close-btn" onClick={onClose}>×</button>
        </div>
        <form onSubmit={handleSubmit} className="recipe-form">
          <div className="form-group">
            <label>Recipe Name</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))}
              required
            />
          </div>
          <div className="form-group">
            <label>Description</label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData(prev => ({ ...prev, description: e.target.value }))}
              required
            />
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Cuisine</label>
              <input
                type="text"
                value={formData.cuisine}
                onChange={(e) => setFormData(prev => ({ ...prev, cuisine: e.target.value }))}
                required
              />
            </div>
            <div className="form-group">
              <label>Servings</label>
              <input
                type="number"
                value={formData.servings}
                onChange={(e) => setFormData(prev => ({ ...prev, servings: parseInt(e.target.value) }))}
                required
              />
            </div>
          </div>
          <div className="form-row">
            <div className="form-group">
              <label>Prep Time</label>
              <input
                type="text"
                placeholder="e.g., 15 mins"
                value={formData.prep_time}
                onChange={(e) => setFormData(prev => ({ ...prev, prep_time: e.target.value }))}
                required
              />
            </div>
            <div className="form-group">
              <label>Cook Time</label>
              <input
                type="text"
                placeholder="e.g., 30 mins"
                value={formData.cook_time}
                onChange={(e) => setFormData(prev => ({ ...prev, cook_time: e.target.value }))}
                required
              />
            </div>
          </div>

          <div className="form-section">
            <h4 className="heading-4">Ingredients</h4>
            {formData.ingredients.map((ing, idx) => (
              <div key={idx} className="form-row">
                <input
                  type="text"
                  placeholder="Name"
                  value={ing.name}
                  onChange={(e) => updateIngredient(idx, 'name', e.target.value)}
                  required
                />
                <input
                  type="text"
                  placeholder="Quantity"
                  value={ing.quantity}
                  onChange={(e) => updateIngredient(idx, 'quantity', e.target.value)}
                  required
                />
                <select
                  value={ing.category}
                  onChange={(e) => updateIngredient(idx, 'category', e.target.value)}
                >
                  <option value="produce">Produce</option>
                  <option value="meat">Meat</option>
                  <option value="dairy">Dairy</option>
                  <option value="pantry">Pantry</option>
                  <option value="other">Other</option>
                </select>
              </div>
            ))}
            <button type="button" onClick={addIngredient} className="btn-secondary">+ Add Ingredient</button>
          </div>

          <div className="form-section">
            <h4 className="heading-4">Instructions</h4>
            {formData.instructions.map((step, idx) => (
              <div key={idx} className="form-group">
                <label>Step {idx + 1}</label>
                <textarea
                  value={step}
                  onChange={(e) => updateInstruction(idx, e.target.value)}
                  required
                />
              </div>
            ))}
            <button type="button" onClick={addInstruction} className="btn-secondary">+ Add Step</button>
          </div>

          <div className="form-actions">
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Recipe</button>
          </div>
        </form>
      </div>
    </div>
  );
}

// Fridge Tab
function FridgeTab({ fridgeItems, addFridgeItem, deleteFridgeItem }) {
  const [showAddForm, setShowAddForm] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    quantity: '',
    category: 'Other',
    expiry_date: ''
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    addFridgeItem(formData);
    setFormData({ name: '', quantity: '', category: 'Other', expiry_date: '' });
    setShowAddForm(false);
  };

  // Sort items by expiry date
  const sortedItems = [...fridgeItems].sort((a, b) => {
    if (!a.expiry_date) return 1;
    if (!b.expiry_date) return -1;
    return new Date(a.expiry_date) - new Date(b.expiry_date);
  });

  const isExpiringSoon = (expiryDate) => {
    if (!expiryDate) return false;
    const today = new Date();
    const expiry = new Date(expiryDate);
    const diffDays = Math.ceil((expiry - today) / (1000 * 60 * 60 * 24));
    return diffDays <= 3 && diffDays >= 0;
  };

  const isExpired = (expiryDate) => {
    if (!expiryDate) return false;
    return new Date(expiryDate) < new Date();
  };

  return (
    <div className="fridge-content">
      <div className="fridge-header">
        <h2 className="heading-3">Fridge Inventory</h2>
        <button onClick={() => setShowAddForm(true)} className="btn-primary">Add Item</button>
      </div>

      <div className="fridge-grid">
        {sortedItems.map(item => (
          <div
            key={item.item_id}
            className={`fridge-item ${isExpired(item.expiry_date) ? 'expired' : ''} ${isExpiringSoon(item.expiry_date) ? 'expiring-soon' : ''}`}
          >
            <div className="fridge-item-header">
              <h4 className="heading-4">{item.name}</h4>
              <button onClick={() => deleteFridgeItem(item.item_id)} className="delete-btn">×</button>
            </div>
            <div className="fridge-item-details">
              <div className="detail-row">
                <span className="label">Quantity:</span>
                <span>{item.quantity}</span>
              </div>
              <div className="detail-row">
                <span className="label">Category:</span>
                <span>{item.category}</span>
              </div>
              {item.expiry_date && (
                <div className="detail-row">
                  <span className="label">Expires:</span>
                  <span className={isExpired(item.expiry_date) ? 'expired-text' : isExpiringSoon(item.expiry_date) ? 'warning-text' : ''}>
                    {new Date(item.expiry_date).toLocaleDateString()}
                    {isExpired(item.expiry_date) && ' (Expired!)'}
                    {isExpiringSoon(item.expiry_date) && !isExpired(item.expiry_date) && ' (Soon!)'}
                  </span>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {showAddForm && (
        <div className="modal-overlay" onClick={() => setShowAddForm(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="heading-3">Add Fridge Item</h3>
              <button className="close-btn" onClick={() => setShowAddForm(false)}>×</button>
            </div>
            <form onSubmit={handleSubmit} className="fridge-form">
              <div className="form-group">
                <label>Item Name</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label>Quantity</label>
                <input
                  type="text"
                  placeholder="e.g., 2L, 500g, 3 pieces"
                  value={formData.quantity}
                  onChange={(e) => setFormData(prev => ({ ...prev, quantity: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label>Category</label>
                <select
                  value={formData.category}
                  onChange={(e) => setFormData(prev => ({ ...prev, category: e.target.value }))}
                >
                  <option value="Produce">Produce</option>
                  <option value="Meat">Meat</option>
                  <option value="Dairy">Dairy</option>
                  <option value="Pantry">Pantry</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="form-group">
                <label>Expiry Date (Optional)</label>
                <input
                  type="date"
                  value={formData.expiry_date}
                  onChange={(e) => setFormData(prev => ({ ...prev, expiry_date: e.target.value }))}
                />
              </div>
              <div className="form-actions">
                <button type="button" onClick={() => setShowAddForm(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Add Item</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// Shopping List Tab
function ShoppingListTab({ shoppingList, loading, generateShoppingList }) {
  // Group items by category
  const groupedItems = shoppingList.reduce((acc, item) => {
    const category = item.category || 'Other';
    if (!acc[category]) acc[category] = [];
    acc[category].push(item);
    return acc;
  }, {});

  return (
    <div className="shopping-content">
      <div className="shopping-header">
        <h2 className="heading-3">Shopping List</h2>
        <button onClick={generateShoppingList} className="btn-primary" disabled={loading}>
          {loading ? 'Generating...' : 'Generate List'}
        </button>
      </div>

      {shoppingList.length === 0 ? (
        <div className="empty-state">
          <p className="body-large">No shopping list generated yet.</p>
          <p className="body-medium">Plan your meals for the week and click "Generate List" to create your shopping list.</p>
        </div>
      ) : (
        <div className="shopping-list">
          {Object.entries(groupedItems).map(([category, items]) => (
            <div key={category} className="shopping-category">
              <h3 className="heading-4">{category}</h3>
              <ul className="shopping-items">
                {items.map((item, idx) => (
                  <li key={idx} className="shopping-item">
                    <span className="item-name">{item.name}</span>
                    <span className="item-quantity">{item.quantity}</span>
                    {item.note && <span className="item-note">{item.note}</span>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// App Router
function AppRouter() {
  const location = useLocation();
  
  // Check for session_id in URL fragment SYNCHRONOUSLY
  if (location.hash?.includes('session_id=')) {
    return <AuthCallback />;
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      />
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

function App() {
  return (
    <Router>
      <AppRouter />
    </Router>
  );
}

export default App;