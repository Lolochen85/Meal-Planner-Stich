import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom';
import { jsPDF } from 'jspdf';
import html2canvas from 'html2canvas';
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
          <h1 className="brand-display">Weekly Meal Planner</h1>
          <p className="login-subtitle">Plan dinners, reduce waste, shop smarter</p>
        </div>
        
        <div className="login-card">
          <h2 className="heading-3">Welcome Back</h2>
          <p className="body-medium" style={{ color: 'var(--text-secondary)', marginBottom: '32px' }}>Sign in to access your meal plans</p>
          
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

// Recipe Card Component (Netflix-style)
function RecipeCard({ recipe, onClick }) {
  return (
    <div className="recipe-card-netflix" onClick={onClick}>
      <div className="recipe-image-container">
        <img src={recipe.image_url} alt={recipe.name} className="recipe-image" />
        {recipe.is_batch_cooking && (
          <div className="batch-badge">🔥 BATCH</div>
        )}
        {recipe.is_freezable && (
          <div className="freezable-badge">❄️ Freezable</div>
        )}
      </div>
      <div className="recipe-card-content">
        <h4 className="recipe-card-title">{recipe.name}</h4>
        <div className="recipe-card-meta">
          <span>⏱️ {recipe.prep_time}</span>
          <span>🍳 {recipe.cook_time}</span>
          <span>💪 {recipe.protein_per_serving}</span>
        </div>
        <p className="recipe-card-description">{recipe.description}</p>
      </div>
    </div>
  );
}

// Dashboard/Main App
function Dashboard({ user }) {
  const [activeTab, setActiveTab] = useState('recipes');
  const [recipes, setRecipes] = useState([]);
  const [recipesByCategory, setRecipesByCategory] = useState({});
  const [categories, setCategories] = useState([]);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [showQuickAdd, setShowQuickAdd] = useState(false);
  const [quickAddRecipe, setQuickAddRecipe] = useState(null);
  const [mealPlan, setMealPlan] = useState(null);
  const [fridgeItems, setFridgeItems] = useState([]);
  const [pantryItems, setPantryItems] = useState([]);
  const [shoppingList, setShoppingList] = useState([]);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  // Helper: clear shopping list state
  const clearShoppingList = () => {
    setShoppingList([]);
  };

  const getWeekStartDate = () => {
    const today = new Date();
    const day = today.getDay();
    const diff = today.getDate() - day + (day === 0 ? -6 : 1);
    const monday = new Date(today.setDate(diff));
    return monday.toISOString().split('T')[0];
  };

  const [currentWeekStart, setCurrentWeekStart] = useState(getWeekStartDate());

  useEffect(() => {
    if (activeTab === 'recipes') fetchRecipes();
    else if (activeTab === 'planner') fetchMealPlan();
    else if (activeTab === 'fridge') fetchFridgeItems();
    else if (activeTab === 'pantry') fetchPantryItems();
    else if (activeTab === 'shopping') generateShoppingList();
  }, [activeTab]);

  const fetchRecipes = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/recipes`, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        setRecipes(data);
        
        // Group recipes by category
        const grouped = data.reduce((acc, recipe) => {
          const cat = recipe.category || 'Other';
          if (!acc[cat]) acc[cat] = [];
          acc[cat].push(recipe);
          return acc;
        }, {});
        
        setRecipesByCategory(grouped);
        setCategories(Object.keys(grouped));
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
              monday: null,
              tuesday: null,
              wednesday: null,
              thursday: null,
              friday: null,
              saturday: null,
              sunday: null
            }
          };
          setMealPlan(emptyPlan);
        }
      }
    } catch (error) {
      console.error('Error fetching meal plan:', error);
    }
  };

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

  const fetchPantryItems = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/pantry-items`, { credentials: 'include' });
      if (response.ok) {
        const data = await response.json();
        setPantryItems(data);
      }
    } catch (error) {
      console.error('Error fetching pantry items:', error);
    }
  };

  const generateShoppingList = async () => {
    setLoading(true);
    try {
      console.log('Generating shopping list for week:', currentWeekStart);
      const response = await fetch(`${BACKEND_URL}/api/shopping-list/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ week_start_date: currentWeekStart })
      });
      const data = await response.json();
      if (response.ok) {
        console.log('Shopping list generated:', data);
        setShoppingList(data.items);
        alert(`✅ Shopping list generated! ${data.items.length} items needed.`);
      } else {
        console.error('Shopping list error:', data);
        alert(data.detail || 'Error generating shopping list');
      }
    } catch (error) {
      console.error('Error generating shopping list:', error);
      alert('❌ Network error - please try again');
    }
    setLoading(false);
  };

  const saveMealPlan = async () => {
    try {
      console.log('Saving meal plan:', mealPlan);
      const response = await fetch(`${BACKEND_URL}/api/meal-plans`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(mealPlan)
      });
      const data = await response.json();
      if (response.ok) {
        alert('✅ Meal plan saved successfully!');
        console.log('Save response:', data);
      } else {
        alert(`❌ Error saving: ${data.detail || 'Unknown error'}`);
        console.error('Save error:', data);
      }
    } catch (error) {
      console.error('Error saving meal plan:', error);
      alert('❌ Network error - please try again');
    }
  };

  const clearMealPlan = async () => {
    if (!window.confirm('Are you sure you want to clear the entire week? This cannot be undone.')) {
      return;
    }
    
    const emptyPlan = {
      week_start_date: currentWeekStart,
      meals: {
        monday: null,
        tuesday: null,
        wednesday: null,
        thursday: null,
        friday: null,
        saturday: null,
        sunday: null
      }
    };
    
    // Clear local state for meal plan and shopping list
    setMealPlan(emptyPlan);
    clearShoppingList();
    
    try {
      const response = await fetch(`${BACKEND_URL}/api/meal-plans`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(emptyPlan)
      });
      if (response.ok) {
        alert('✅ Week cleared!');
      }
    } catch (error) {
      console.error('Error clearing meal plan:', error);
    }
  };

  const updateMealPlanRecipe = (day, recipeId) => {
    setMealPlan(prev => ({
      ...prev,
      meals: {
        ...prev.meals,
        [day]: recipeId
      }
    }));
  };

  const handleQuickAdd = (recipe) => {
    setQuickAddRecipe(recipe);
    setShowQuickAdd(true);
  };

  const addRecipeToDay = async (day) => {
    if (!mealPlan || !quickAddRecipe) return;
    
    // Update meal plan
    const updatedPlan = {
      ...mealPlan,
      meals: {
        ...mealPlan.meals,
        [day]: quickAddRecipe.recipe_id
      }
    };
    
    setMealPlan(updatedPlan);
    
    // Save to backend
    try {
      const response = await fetch(`${BACKEND_URL}/api/meal-plans`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(updatedPlan)
      });
      if (response.ok) {
        alert(`✅ ${quickAddRecipe.name} added to ${day}!`);
        setShowQuickAdd(false);
        setQuickAddRecipe(null);
      }
    } catch (error) {
      console.error('Error adding recipe:', error);
      alert('Error adding recipe');
    }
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

  const updateFridgeItem = async (itemId, updates) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/fridge-items/${itemId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(updates)
      });
      if (response.ok) {
        fetchFridgeItems();
      }
    } catch (error) {
      console.error('Error updating fridge item:', error);
    }
  };

  const addPantryItem = async (item) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/pantry-items`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(item)
      });
      if (response.ok) {
        fetchPantryItems();
      }
    } catch (error) {
      console.error('Error adding pantry item:', error);
    }
  };

  const deletePantryItem = async (itemId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/pantry-items/${itemId}`, {
        method: 'DELETE',
        credentials: 'include'
      });
      if (response.ok) {
        fetchPantryItems();
      }
    } catch (error) {
      console.error('Error deleting pantry item:', error);
    }
  };

  const updatePantryItem = async (itemId, updates) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/pantry-items/${itemId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify(updates)
      });
      if (response.ok) {
        fetchPantryItems();
      }
    } catch (error) {
      console.error('Error updating pantry item:', error);
    }
  };

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="dashboard-header">
        <div className="header-content">
          <h1 className="heading-2">🍽️ Weekly Meal Planner</h1>
          <div className="header-right">
            <span className="body-medium">{user?.name}</span>
            <button onClick={handleLogout} className="btn-secondary">Logout</button>
          </div>
        </div>
      </header>

      {/* Navigation */}
      <nav className="dashboard-nav">
        <button className={`nav-tab ${activeTab === 'recipes' ? 'active' : ''}`} onClick={() => setActiveTab('recipes')}>
          🍳 Browse Recipes
        </button>
        <button className={`nav-tab ${activeTab === 'planner' ? 'active' : ''}`} onClick={() => setActiveTab('planner')}>
          📅 Dinner Planner
        </button>
        <button className={`nav-tab ${activeTab === 'fridge' ? 'active' : ''}`} onClick={() => setActiveTab('fridge')}>
          🧊 Fridge
        </button>
        <button className={`nav-tab ${activeTab === 'pantry' ? 'active' : ''}`} onClick={() => setActiveTab('pantry')}>
          🏺 Pantry
        </button>
        <button className={`nav-tab ${activeTab === 'shopping' ? 'active' : ''}`} onClick={() => setActiveTab('shopping')}>
          🛒 Shopping List
        </button>
      </nav>

      {/* Content */}
      <main className="dashboard-content">
        {activeTab === 'recipes' && (
          <div className="recipes-netflix">
            <h2 className="section-title">🍽️ Browse Recipes by Category</h2>
            <p className="section-subtitle">Swipe left to see more recipes in each category</p>
            
            {categories.map(category => (
              <div key={category} className="category-section">
                <h3 className="category-title">{getCategoryIcon(category)} {category}</h3>
                <div className="recipe-row">
                  {recipesByCategory[category]?.map(recipe => (
                    <div key={recipe.recipe_id} className="recipe-card-netflix">
                      <div className="recipe-image-container" onClick={() => setSelectedRecipe(recipe)}>
                        <img src={recipe.image_url} alt={recipe.name} className="recipe-image" />
                        {recipe.is_batch_cooking && <div className="batch-badge">🔥 BATCH</div>}
                        {recipe.is_freezable && <div className="freezable-badge">❄️ Freezable</div>}
                      </div>
                      <div className="recipe-card-content">
                        <h4 className="recipe-card-title">{recipe.name}</h4>
                        <div className="recipe-card-meta">
                          <span>⏱️ {recipe.prep_time}</span>
                          <span>🍳 {recipe.cook_time}</span>
                          <span>💪 {recipe.protein_per_serving}</span>
                          {recipe.is_batch_cooking && (
                            <span className="batch-tag-base">{recipe.batch_group || 'Batch Base'}</span>
                          )}
                          {recipe.batch_base_id && !recipe.is_batch_cooking && (
                            <span className="batch-tag-meal">{recipe.batch_group ? `${recipe.batch_group} Meal` : 'Batch Meal'}</span>
                          )}
                        </div>
                        <p className="recipe-card-description">{recipe.description}</p>
                        <button 
                          onClick={() => handleQuickAdd(recipe)} 
                          className="btn-quick-add"
                        >
                          + Add to Week
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        {activeTab === 'planner' && mealPlan && (
          <MealPlannerTab
            mealPlan={mealPlan}
            recipes={recipes}
            updateMealPlanRecipe={updateMealPlanRecipe}
            saveMealPlan={saveMealPlan}
            clearMealPlan={clearMealPlan}
            currentWeekStart={currentWeekStart}
            onOpenRecipe={setSelectedRecipe}
          />
        )}

        {activeTab === 'fridge' && (
          <FridgeTab
            fridgeItems={fridgeItems}
            addFridgeItem={addFridgeItem}
            deleteFridgeItem={deleteFridgeItem}
            updateFridgeItem={updateFridgeItem}
          />
        )}

        {activeTab === 'pantry' && (
          <PantryTab
            pantryItems={pantryItems}
            addPantryItem={addPantryItem}
            deletePantryItem={deletePantryItem}
            updatePantryItem={updatePantryItem}
          />
        )}

        {activeTab === 'shopping' && (
          <ShoppingListTab
            shoppingList={shoppingList}
            loading={loading}
            generateShoppingList={generateShoppingList}
            mealPlan={mealPlan}
            recipes={recipes}
            onOpenRecipe={setSelectedRecipe}
          />
        )}
      </main>

      {/* Recipe Detail Modal */}
      {selectedRecipe && (
        <RecipeDetailsModal recipe={selectedRecipe} onClose={() => setSelectedRecipe(null)} />
      )}

      {/* Quick Add Modal */}
      {showQuickAdd && quickAddRecipe && (
        <div className="modal-overlay" onClick={() => setShowQuickAdd(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="heading-3">Add "{quickAddRecipe.name}" to which day?</h3>
              <button className="close-btn" onClick={() => setShowQuickAdd(false)}>×</button>
            </div>
            <div className="quick-add-days">
              {['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
                .filter(day => !mealPlan?.meals[day])  // Only show days without recipes
                .map(day => (
                  <button 
                    key={day} 
                    className="day-quick-add-btn"
                    onClick={() => addRecipeToDay(day)}
                  >
                    {day.charAt(0).toUpperCase() + day.slice(1)}
                  </button>
                ))}
            </div>
            {['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
              .filter(day => !mealPlan?.meals[day]).length === 0 && (
              <p style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                All days are filled! Remove a recipe first to add this one.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// Helper function for category icons
function getCategoryIcon(category) {
  const icons = {
    'Red Meat': '🥩',
    'Poultry': '🍗',
    'Fish & Seafood': '🐟',
    'Vegetarian': '🧀',
    'Pork': '🥓'
  };
  return icons[category] || '🍽️';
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
          <img src={recipe.image_url} alt={recipe.name} className="recipe-detail-image" />
          <p className="body-medium">{recipe.description}</p>
          
          <div className="recipe-info-grid">
            <div className="info-item"><span className="label">Cuisine:</span><span>{recipe.cuisine}</span></div>
            <div className="info-item"><span className="label">Servings:</span><span>{recipe.servings}</span></div>
            <div className="info-item"><span className="label">Prep:</span><span>{recipe.prep_time}</span></div>
            <div className="info-item"><span className="label">Cook:</span><span>{recipe.cook_time}</span></div>
            <div className="info-item"><span className="label">Protein:</span><span>{recipe.protein_per_serving}</span></div>
            <div className="info-item"><span className="label">Freezable:</span><span>{recipe.is_freezable ? '✅ Yes' : '❌ No'}</span></div>
          </div>

          {recipe.batch_yield && (
            <div className="batch-info">
              <h4 className="heading-4">Batch Yield</h4>
              <p>{recipe.batch_yield}</p>
            </div>
          )}

          <div className="recipe-section">
            <h4 className="heading-4">Ingredients</h4>
            <ul className="ingredients-list">
              {recipe.ingredients.map((ing, idx) => (
                <li key={idx}>
                  <span className="ingredient-quantity">{ing.quantity}</span>
                  <span className="ingredient-name">{ing.name}</span>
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

// Meal Planner Tab (Dinner Only)
function MealPlannerTab({ mealPlan, recipes, updateMealPlanRecipe, saveMealPlan, clearMealPlan, currentWeekStart, onOpenRecipe }) {
  const [selectedDay, setSelectedDay] = useState(null);
  const [showRecipeSelector, setShowRecipeSelector] = useState(false);

  const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];

  const openRecipeSelector = (day) => {
    setSelectedDay(day);
    setShowRecipeSelector(true);
  };

  const selectRecipe = (recipeId) => {
    updateMealPlanRecipe(selectedDay, recipeId);
    setShowRecipeSelector(false);
  };

  const getRecipe = (recipeId) => {
    return recipes.find(r => r.recipe_id === recipeId);
  };

  const exportToPDF = async () => {
    try {
      alert('Preparing your one-page meal plan… this may take a moment.');

      // Create a landscape A4 PDF - single page
      const pdf = new jsPDF('landscape', 'mm', 'a4');
      const pageWidth = pdf.internal.pageSize.getWidth(); // 297mm
      const pageHeight = pdf.internal.pageSize.getHeight(); // 210mm
      
      // Tight margins for maximum space
      const margin = 6;
      const printWidth = pageWidth - (margin * 2);
      const printHeight = pageHeight - (margin * 2);
      
      // ========== SINGLE PAGE: COMPLETE MEAL PLAN ==========
      // Compact title bar
      const titleHeight = 10;
      pdf.setFillColor(229, 9, 20);
      pdf.rect(margin, margin, printWidth, titleHeight, 'F');
      pdf.setTextColor(255, 255, 255);
      pdf.setFontSize(12);
      pdf.setFont('helvetica', 'bold');
      const weekDate = new Date(currentWeekStart).toLocaleDateString('en-GB', { 
        day: 'numeric', month: 'long', year: 'numeric' 
      });
      pdf.text(`Weekly Meal Plan - Week of ${weekDate}`, pageWidth / 2, margin + 7, { align: 'center' });
      
      // Calculate card dimensions for 7 columns
      const gridTop = margin + titleHeight + 3;
      const gridHeight = printHeight - titleHeight - 6;
      const cardWidth = (printWidth - 6) / 7;
      const gap = 1;
      
      const dayAbbrev = {
        'monday': 'MON', 'tuesday': 'TUE', 'wednesday': 'WED', 
        'thursday': 'THU', 'friday': 'FRI', 'saturday': 'SAT', 'sunday': 'SUN'
      };
      
      // Process each day
      for (let i = 0; i < days.length; i++) {
        const day = days[i];
        const recipe = getRecipe(mealPlan.meals[day]);
        const x = margin + (i * (cardWidth + gap));
        const y = gridTop;
        
        // Card background
        pdf.setFillColor(250, 250, 250);
        pdf.roundedRect(x, y, cardWidth, gridHeight, 1.5, 1.5, 'F');
        pdf.setDrawColor(220, 220, 220);
        pdf.roundedRect(x, y, cardWidth, gridHeight, 1.5, 1.5, 'S');
        
        // Day header
        const headerHeight = 7;
        pdf.setFillColor(51, 51, 51);
        pdf.roundedRect(x, y, cardWidth, headerHeight, 1.5, 1.5, 'F');
        pdf.rect(x, y + headerHeight - 1.5, cardWidth, 1.5, 'F');
        
        pdf.setTextColor(255, 255, 255);
        pdf.setFontSize(8);
        pdf.setFont('helvetica', 'bold');
        pdf.text(dayAbbrev[day], x + cardWidth / 2, y + 5, { align: 'center' });
        
        let currentY = y + headerHeight + 2;
        
        if (recipe) {
          // Recipe image (small)
          const imageHeight = 22;
          try {
            const img = new Image();
            img.crossOrigin = 'anonymous';
            await new Promise((resolve, reject) => {
              img.onload = resolve;
              img.onerror = reject;
              img.src = recipe.image_url;
              setTimeout(reject, 2000);
            });
            
            const imgAspect = img.width / img.height;
            let imgWidth = cardWidth - 4;
            let imgHeight = imgWidth / imgAspect;
            if (imgHeight > imageHeight) {
              imgHeight = imageHeight;
              imgWidth = imgHeight * imgAspect;
            }
            const imgX = x + (cardWidth - imgWidth) / 2;
            pdf.addImage(img, 'JPEG', imgX, currentY, imgWidth, imgHeight);
          } catch (imgErr) {
            pdf.setFillColor(230, 230, 230);
            pdf.rect(x + 2, currentY, cardWidth - 4, imageHeight, 'F');
          }
          currentY += imageHeight + 2;
          
          // Recipe name (compact)
          pdf.setTextColor(33, 33, 33);
          pdf.setFontSize(6.5);
          pdf.setFont('helvetica', 'bold');
          const nameLines = pdf.splitTextToSize(recipe.name, cardWidth - 4);
          nameLines.slice(0, 2).forEach((line, idx) => {
            pdf.text(line, x + 2, currentY + (idx * 3));
          });
          currentY += Math.min(nameLines.length, 2) * 3 + 1;
          
          // Prep & Cook time
          pdf.setFontSize(5);
          pdf.setFont('helvetica', 'normal');
          pdf.setTextColor(100, 100, 100);
          pdf.text(`${recipe.prep_time} prep | ${recipe.cook_time} cook`, x + 2, currentY);
          currentY += 4;
          
          // Divider
          pdf.setDrawColor(200, 200, 200);
          pdf.line(x + 2, currentY, x + cardWidth - 2, currentY);
          currentY += 2;
          
          // KEY INGREDIENTS (compact list)
          pdf.setTextColor(229, 9, 20);
          pdf.setFontSize(5.5);
          pdf.setFont('helvetica', 'bold');
          pdf.text('INGREDIENTS', x + 2, currentY);
          currentY += 3;
          
          pdf.setTextColor(50, 50, 50);
          pdf.setFontSize(5);
          pdf.setFont('helvetica', 'normal');
          
          const ingredients = recipe.ingredients || [];
          const maxIngs = 8;
          ingredients.slice(0, maxIngs).forEach((ing) => {
            if (currentY < y + gridHeight - 35) {
              const ingText = ing.quantity ? `${ing.quantity} ${ing.name}` : ing.name;
              const truncated = ingText.length > 28 ? ingText.substring(0, 26) + '..' : ingText;
              pdf.text(`• ${truncated}`, x + 2, currentY);
              currentY += 2.8;
            }
          });
          if (ingredients.length > maxIngs) {
            pdf.setTextColor(120, 120, 120);
            pdf.text(`+${ingredients.length - maxIngs} more`, x + 2, currentY);
            currentY += 3;
          }
          
          currentY += 1;
          
          // Divider
          pdf.setDrawColor(200, 200, 200);
          pdf.line(x + 2, currentY, x + cardWidth - 2, currentY);
          currentY += 2;
          
          // QUICK STEPS (very condensed)
          pdf.setTextColor(229, 9, 20);
          pdf.setFontSize(5.5);
          pdf.setFont('helvetica', 'bold');
          pdf.text('STEPS', x + 2, currentY);
          currentY += 3;
          
          pdf.setTextColor(50, 50, 50);
          pdf.setFontSize(4.5);
          pdf.setFont('helvetica', 'normal');
          
          const instructions = recipe.instructions || [];
          const maxSteps = 5;
          const remainingSpace = y + gridHeight - currentY - 3;
          const stepHeight = Math.min(remainingSpace / Math.min(instructions.length, maxSteps), 8);
          
          instructions.slice(0, maxSteps).forEach((step, idx) => {
            if (currentY < y + gridHeight - 3) {
              const truncated = step.length > 45 ? step.substring(0, 42) + '...' : step;
              const stepLines = pdf.splitTextToSize(`${idx + 1}. ${truncated}`, cardWidth - 4);
              stepLines.slice(0, 2).forEach((line, lineIdx) => {
                if (currentY < y + gridHeight - 3) {
                  pdf.text(line, x + 2, currentY);
                  currentY += 2.5;
                }
              });
            }
          });
          
        } else {
          // Empty day
          currentY = y + gridHeight / 2;
          pdf.setTextColor(180, 180, 180);
          pdf.setFontSize(7);
          pdf.setFont('helvetica', 'italic');
          pdf.text('No meal', x + cardWidth / 2, currentY, { align: 'center' });
          pdf.text('planned', x + cardWidth / 2, currentY + 5, { align: 'center' });
        }
      }
      
      // Footer
      pdf.setTextColor(150, 150, 150);
      pdf.setFontSize(5);
      pdf.text('Generated with Weekly Meal Planner', pageWidth / 2, pageHeight - 2, { align: 'center' });
      
      pdf.save(`meal-plan-${currentWeekStart}.pdf`);
      alert('PDF exported! One page with everything you need. 🎉');
      
    } catch (err) {
      console.error('Error exporting PDF', err);
      alert('Failed to export PDF. Please try again.');
    }
  };
        'monday': 'MON', 'tuesday': 'TUE', 'wednesday': 'WED', 
        'thursday': 'THU', 'friday': 'FRI', 'saturday': 'SAT', 'sunday': 'SUN'
      };
      
      const dayFull = {
        'monday': 'Monday', 'tuesday': 'Tuesday', 'wednesday': 'Wednesday', 
        'thursday': 'Thursday', 'friday': 'Friday', 'saturday': 'Saturday', 'sunday': 'Sunday'
      };
      
      // Process each day for overview
      for (let i = 0; i < days.length; i++) {
        const day = days[i];
        const recipe = getRecipe(mealPlan.meals[day]);
        const x = margin + (i * (cardWidth + gap));
        const y = gridTop;
        
        // Card background
        pdf.setFillColor(245, 245, 245);
        pdf.roundedRect(x, y, cardWidth, cardHeight, 2, 2, 'F');
        
        // Day header
        const headerHeight = 10;
        pdf.setFillColor(51, 51, 51);
        pdf.roundedRect(x, y, cardWidth, headerHeight, 2, 2, 'F');
        pdf.setFillColor(51, 51, 51);
        pdf.rect(x, y + headerHeight - 2, cardWidth, 2, 'F');
        
        pdf.setTextColor(255, 255, 255);
        pdf.setFontSize(11);
        pdf.setFont('helvetica', 'bold');
        pdf.text(dayAbbrev[day], x + cardWidth / 2, y + 7, { align: 'center' });
        
        if (recipe) {
          const imageY = y + headerHeight + 2;
          const imageHeight = cardHeight * 0.5;
          
          try {
            const img = new Image();
            img.crossOrigin = 'anonymous';
            await new Promise((resolve, reject) => {
              img.onload = resolve;
              img.onerror = reject;
              img.src = recipe.image_url;
              setTimeout(reject, 3000);
            });
            
            const imgAspect = img.width / img.height;
            let imgWidth = cardWidth - 4;
            let imgHeight = imgWidth / imgAspect;
            if (imgHeight > imageHeight) {
              imgHeight = imageHeight;
              imgWidth = imgHeight * imgAspect;
            }
            const imgX = x + (cardWidth - imgWidth) / 2;
            pdf.addImage(img, 'JPEG', imgX, imageY, imgWidth, imgHeight);
          } catch (imgErr) {
            pdf.setFillColor(200, 200, 200);
            pdf.rect(x + 2, imageY, cardWidth - 4, imageHeight, 'F');
          }
          
          const textY = y + headerHeight + cardHeight * 0.55;
          pdf.setTextColor(33, 33, 33);
          pdf.setFontSize(8);
          pdf.setFont('helvetica', 'bold');
          
          const maxWidth = cardWidth - 4;
          const lines = pdf.splitTextToSize(recipe.name, maxWidth);
          const displayLines = lines.slice(0, 3);
          displayLines.forEach((line, lineIdx) => {
            pdf.text(line, x + cardWidth / 2, textY + (lineIdx * 4), { align: 'center' });
          });
          
          const prepY = textY + (displayLines.length * 4) + 3;
          pdf.setFont('helvetica', 'normal');
          pdf.setFontSize(7);
          pdf.setTextColor(100, 100, 100);
          pdf.text(`Prep: ${recipe.prep_time} | Cook: ${recipe.cook_time}`, x + cardWidth / 2, prepY, { align: 'center' });
          
        } else {
          pdf.setTextColor(150, 150, 150);
          pdf.setFontSize(9);
          pdf.setFont('helvetica', 'italic');
          pdf.text('No meal', x + cardWidth / 2, y + cardHeight / 2 + 5, { align: 'center' });
          pdf.text('planned', x + cardWidth / 2, y + cardHeight / 2 + 12, { align: 'center' });
        }
      }
      
      // Footer on page 1
      pdf.setTextColor(150, 150, 150);
      pdf.setFontSize(7);
      pdf.text('Page 1 - Weekly Overview | Detailed recipes on following pages', pageWidth / 2, pageHeight - 3, { align: 'center' });
      
      // ========== PAGES 2+: DETAILED RECIPE PAGES ==========
      // Create pages with 2 recipes per page (side by side)
      const recipesWithDays = days
        .map(day => ({ day, recipe: getRecipe(mealPlan.meals[day]) }))
        .filter(item => item.recipe);
      
      for (let i = 0; i < recipesWithDays.length; i += 2) {
        pdf.addPage('a4', 'landscape');
        
        // Process up to 2 recipes per page
        for (let j = 0; j < 2 && (i + j) < recipesWithDays.length; j++) {
          const { day, recipe } = recipesWithDays[i + j];
          const colWidth = (printWidth - 10) / 2;
          const colX = margin + (j * (colWidth + 10));
          let currentY = margin;
          
          // Day & Recipe Header
          pdf.setFillColor(229, 9, 20);
          pdf.rect(colX, currentY, colWidth, 12, 'F');
          pdf.setTextColor(255, 255, 255);
          pdf.setFontSize(12);
          pdf.setFont('helvetica', 'bold');
          pdf.text(dayFull[day].toUpperCase(), colX + 5, currentY + 8);
          currentY += 15;
          
          // Recipe name
          pdf.setTextColor(33, 33, 33);
          pdf.setFontSize(14);
          pdf.setFont('helvetica', 'bold');
          const nameLines = pdf.splitTextToSize(recipe.name, colWidth - 10);
          nameLines.slice(0, 2).forEach((line, idx) => {
            pdf.text(line, colX + 5, currentY + (idx * 6));
          });
          currentY += (Math.min(nameLines.length, 2) * 6) + 3;
          
          // Prep & Cook time
          pdf.setFontSize(9);
          pdf.setFont('helvetica', 'normal');
          pdf.setTextColor(100, 100, 100);
          pdf.text(`Prep: ${recipe.prep_time} | Cook: ${recipe.cook_time} | Serves: ${recipe.servings}`, colX + 5, currentY);
          currentY += 8;
          
          // Divider
          pdf.setDrawColor(200, 200, 200);
          pdf.line(colX + 5, currentY, colX + colWidth - 5, currentY);
          currentY += 5;
          
          // INGREDIENTS section
          pdf.setTextColor(229, 9, 20);
          pdf.setFontSize(10);
          pdf.setFont('helvetica', 'bold');
          pdf.text('INGREDIENTS', colX + 5, currentY);
          currentY += 5;
          
          pdf.setTextColor(33, 33, 33);
          pdf.setFontSize(8);
          pdf.setFont('helvetica', 'normal');
          
          const ingredients = recipe.ingredients || [];
          const maxIngredients = 12;
          ingredients.slice(0, maxIngredients).forEach((ing, idx) => {
            const ingText = ing.quantity ? `${ing.quantity} ${ing.name}` : ing.name;
            const ingLines = pdf.splitTextToSize(`• ${ingText}`, colWidth - 15);
            ingLines.slice(0, 1).forEach(line => {
              if (currentY < pageHeight - 30) {
                pdf.text(line, colX + 7, currentY);
                currentY += 4;
              }
            });
          });
          
          if (ingredients.length > maxIngredients) {
            pdf.setTextColor(100, 100, 100);
            pdf.text(`+ ${ingredients.length - maxIngredients} more...`, colX + 7, currentY);
            currentY += 4;
          }
          
          currentY += 3;
          
          // Divider
          pdf.setDrawColor(200, 200, 200);
          pdf.line(colX + 5, currentY, colX + colWidth - 5, currentY);
          currentY += 5;
          
          // QUICK STEPS section
          pdf.setTextColor(229, 9, 20);
          pdf.setFontSize(10);
          pdf.setFont('helvetica', 'bold');
          pdf.text('QUICK STEPS', colX + 5, currentY);
          currentY += 5;
          
          pdf.setTextColor(33, 33, 33);
          pdf.setFontSize(8);
          pdf.setFont('helvetica', 'normal');
          
          const instructions = recipe.instructions || [];
          const maxSteps = 6;
          instructions.slice(0, maxSteps).forEach((step, idx) => {
            // Truncate long steps
            let stepText = step.length > 100 ? step.substring(0, 97) + '...' : step;
            const stepLines = pdf.splitTextToSize(`${idx + 1}. ${stepText}`, colWidth - 15);
            stepLines.slice(0, 2).forEach(line => {
              if (currentY < pageHeight - 15) {
                pdf.text(line, colX + 7, currentY);
                currentY += 4;
              }
            });
            currentY += 1;
          });
          
          if (instructions.length > maxSteps) {
            pdf.setTextColor(100, 100, 100);
            pdf.text(`+ ${instructions.length - maxSteps} more steps...`, colX + 7, currentY);
          }
        }
        
        // Page footer
        pdf.setTextColor(150, 150, 150);
        pdf.setFontSize(7);
        const pageNum = Math.floor(i / 2) + 2;
        pdf.text(`Page ${pageNum} - Recipe Details`, pageWidth / 2, pageHeight - 3, { align: 'center' });
      }
      
      pdf.save(`meal-plan-${currentWeekStart}.pdf`);
      alert('PDF exported! Check your Downloads folder. 🎉\n\nPage 1: Weekly overview for the fridge\nFollowing pages: Detailed recipes with ingredients & steps');
      
    } catch (err) {
      console.error('Error exporting PDF', err);
      alert('Failed to export PDF. Please try again.');
    }
  };

  return (
    <div className="meal-planner-content">
      <div className="planner-header">
        <div>
          <h2 className="heading-3">📅 This Week's Dinners</h2>
          <span className="body-medium">Week of {new Date(currentWeekStart).toLocaleDateString()}</span>
        </div>
        <div className="planner-actions">
          <button 
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              console.log('Export button clicked');
              exportToPDF();
            }} 
            className="btn-secondary"
          >
            📄 Export PDF
          </button>
          <button 
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              console.log('Clear button clicked');
              clearMealPlan();
            }} 
            className="btn-secondary"
          >
            🗑️ Clear Week
          </button>
          <button 
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              console.log('Save button clicked');
              saveMealPlan();
            }} 
            className="btn-primary"
          >
            💾 Save Plan
          </button>
        </div>
      </div>

      <div className="week-planner">
        {days.map(day => {
          const recipe = getRecipe(mealPlan.meals[day]);
          return (
            <div key={day} className="day-planner-card">
              <div className="day-header" onClick={() => openRecipeSelector(day)}>
                <h3 className="day-name">{day.charAt(0).toUpperCase() + day.slice(1)}</h3>
              </div>
              {recipe ? (
                <div className="planned-meal" onClick={() => onOpenRecipe && onOpenRecipe(recipe)}>
                  <img src={recipe.image_url} alt={recipe.name} className="planned-meal-image" />
                  <div className="planned-meal-info">
                    <h4>{recipe.name}</h4>
                    <div className="meal-meta">
                      <span className="meal-prep">⏱️ {recipe.prep_time}</span>
                      <span className="meal-protein">💪 {recipe.protein_per_serving}</span>
                      {recipe.is_batch_cooking && (
                        <span className="batch-tag-base">{recipe.batch_group || 'Batch Base'}</span>
                      )}
                      {recipe.batch_base_id && !recipe.is_batch_cooking && (
                        <span className="batch-tag-meal">{recipe.batch_group ? `${recipe.batch_group} Meal` : 'Batch Meal'}</span>
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="empty-meal" onClick={() => openRecipeSelector(day)}>
                  <span>+ Add Dinner</span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {showRecipeSelector && (
        <div className="modal-overlay" onClick={() => setShowRecipeSelector(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="heading-3">Select Dinner for {selectedDay}</h3>
              <button className="close-btn" onClick={() => setShowRecipeSelector(false)}>×</button>
            </div>
            <div className="recipe-selector-grid">
              <div className="recipe-selector-item" onClick={() => selectRecipe(null)}>
                <div className="recipe-name">❌ No Dinner</div>
              </div>
              {recipes.map(recipe => (
                <div key={recipe.recipe_id} className="recipe-selector-item" onClick={() => selectRecipe(recipe.recipe_id)}>
                  <img src={recipe.image_url} alt={recipe.name} className="selector-image" />
                  <div className="recipe-name">{recipe.name}</div>
                  <div className="recipe-meta">⏱️ {recipe.prep_time} • 💪 {recipe.protein_per_serving}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// Fridge Tab
function FridgeTab({ fridgeItems, addFridgeItem, deleteFridgeItem, updateFridgeItem }) {
  const [showAddForm, setShowAddForm] = useState(false);
  const [editingItemId, setEditingItemId] = useState(null);
  const [formData, setFormData] = useState({ name: '', quantity: '', category: 'Other', expiry_date: '' });

  const openAddForm = () => {
    setEditingItemId(null);
    setFormData({ name: '', quantity: '', category: 'Other', expiry_date: '' });
    setShowAddForm(true);
  };

  const openEditForm = (item) => {
    setEditingItemId(item.item_id);
    setFormData({
      name: item.name || '',
      quantity: item.quantity || '',
      category: item.category || 'Other',
      expiry_date: item.expiry_date || ''
    });
    setShowAddForm(true);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (editingItemId) {
      updateFridgeItem(editingItemId, formData);
    } else {
      addFridgeItem(formData);
    }
    setFormData({ name: '', quantity: '', category: 'Other', expiry_date: '' });
    setEditingItemId(null);
    setShowAddForm(false);
  };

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
        <h2 className="heading-3">🧊 Fridge Inventory</h2>
        <button onClick={openAddForm} className="btn-primary">+ Add Item</button>
      </div>

      <div className="fridge-grid">
        {sortedItems.map(item => (
          <div key={item.item_id} className={`fridge-item ${isExpired(item.expiry_date) ? 'expired' : ''} ${isExpiringSoon(item.expiry_date) ? 'expiring-soon' : ''}`}>
            <div className="fridge-item-header">
              <h4 className="heading-4">{item.name}</h4>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => openEditForm(item)} className="btn-secondary" style={{ padding: '4px 8px', fontSize: '12px' }}>Edit</button>
                <button onClick={() => deleteFridgeItem(item.item_id)} className="delete-btn">×</button>
              </div>
            </div>
            <div className="fridge-item-details">
              <div className="detail-row"><span className="label">Quantity:</span><span>{item.quantity}</span></div>
              <div className="detail-row"><span className="label">Category:</span><span>{item.category}</span></div>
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
              <h3 className="heading-3">{editingItemId ? 'Edit Fridge Item' : 'Add Fridge Item'}</h3>
              <button className="close-btn" onClick={() => setShowAddForm(false)}>×</button>
            </div>
            <form onSubmit={handleSubmit} className="fridge-form">
              <div className="form-group">
                <label>Item Name</label>
                <input type="text" value={formData.name} onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label>Quantity</label>
                <input type="text" placeholder="e.g., 2L, 500g" value={formData.quantity} onChange={(e) => setFormData(prev => ({ ...prev, quantity: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label>Category</label>
                <select value={formData.category} onChange={(e) => setFormData(prev => ({ ...prev, category: e.target.value }))}>
                  <option value="Produce">Produce</option>
                  <option value="Meat">Meat</option>
                  <option value="Dairy">Dairy</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="form-group">
                <label>Expiry Date</label>
                <input type="date" value={formData.expiry_date} onChange={(e) => setFormData(prev => ({ ...prev, expiry_date: e.target.value }))} />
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

// Pantry Tab
function PantryTab({ pantryItems, addPantryItem, deletePantryItem, updatePantryItem }) {
  const [showAddForm, setShowAddForm] = useState(false);
  const [editingItemId, setEditingItemId] = useState(null);
  const [formData, setFormData] = useState({ name: '', quantity: '', category: 'Pantry', best_before_date: '' });

  const openAddForm = () => {
    setEditingItemId(null);
    setFormData({ name: '', quantity: '', category: 'Pantry', best_before_date: '' });
    setShowAddForm(true);
  };

  const openEditForm = (item) => {
    setEditingItemId(item.item_id);
    setFormData({
      name: item.name || '',
      quantity: item.quantity || '',
      category: item.category || 'Pantry',
      best_before_date: item.best_before_date || ''
    });
    setShowAddForm(true);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (editingItemId) {
      updatePantryItem(editingItemId, formData);
    } else {
      addPantryItem(formData);
    }
    setFormData({ name: '', quantity: '', category: 'Pantry', best_before_date: '' });
    setEditingItemId(null);
    setShowAddForm(false);
  };

  const sortedItems = [...pantryItems].sort((a, b) => {
    if (!a.best_before_date) return 1;
    if (!b.best_before_date) return -1;
    return new Date(a.best_before_date) - new Date(b.best_before_date);
  });

  const isExpiringSoon = (bestBefore) => {
    if (!bestBefore) return false;
    const today = new Date();
    const expiry = new Date(bestBefore);
    const diffDays = Math.ceil((expiry - today) / (1000 * 60 * 60 * 24));
    return diffDays <= 7 && diffDays >= 0; // 7 days for pantry
  };

  const isExpired = (bestBefore) => {
    if (!bestBefore) return false;
    return new Date(bestBefore) < new Date();
  };

  return (
    <div className="fridge-content">
      <div className="fridge-header">
        <h2 className="heading-3">🏺 Pantry Inventory</h2>
        <button onClick={openAddForm} className="btn-primary">+ Add Item</button>
      </div>

      <div className="fridge-grid">
        {sortedItems.map(item => (
          <div key={item.item_id} className={`fridge-item ${isExpired(item.best_before_date) ? 'expired' : ''} ${isExpiringSoon(item.best_before_date) ? 'expiring-soon' : ''}`}>
            <div className="fridge-item-header">
              <h4 className="heading-4">{item.name}</h4>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => openEditForm(item)} className="btn-secondary" style={{ padding: '4px 8px', fontSize: '12px' }}>Edit</button>
                <button onClick={() => deletePantryItem(item.item_id)} className="delete-btn">×</button>
              </div>
            </div>
            <div className="fridge-item-details">
              <div className="detail-row"><span className="label">Quantity:</span><span>{item.quantity}</span></div>
              <div className="detail-row"><span className="label">Category:</span><span>{item.category}</span></div>
              {item.best_before_date && (
                <div className="detail-row">
                  <span className="label">Best Before:</span>
                  <span className={isExpired(item.best_before_date) ? 'expired-text' : isExpiringSoon(item.best_before_date) ? 'warning-text' : ''}>
                    {new Date(item.best_before_date).toLocaleDateString()}
                    {isExpired(item.best_before_date) && ' (Expired!)'}
                    {isExpiringSoon(item.best_before_date) && !isExpired(item.best_before_date) && ' (Soon!)'}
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
              <h3 className="heading-3">{editingItemId ? 'Edit Pantry Item' : 'Add Pantry Item'}</h3>
              <button className="close-btn" onClick={() => setShowAddForm(false)}>×</button>
            </div>
            <form onSubmit={handleSubmit} className="fridge-form">
              <div className="form-group">
                <label>Item Name</label>
                <input type="text" value={formData.name} onChange={(e) => setFormData(prev => ({ ...prev, name: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label>Quantity</label>
                <input type="text" placeholder="e.g., 1kg, 500g, 2 cans" value={formData.quantity} onChange={(e) => setFormData(prev => ({ ...prev, quantity: e.target.value }))} required />
              </div>
              <div className="form-group">
                <label>Category</label>
                <select value={formData.category} onChange={(e) => setFormData(prev => ({ ...prev, category: e.target.value }))}>
                  <option value="Grains">Grains</option>
                  <option value="Canned Goods">Canned Goods</option>
                  <option value="Spices">Spices</option>
                  <option value="Baking">Baking</option>
                  <option value="Pasta & Rice">Pasta & Rice</option>
                  <option value="Oils & Sauces">Oils & Sauces</option>
                  <option value="Pantry">Pantry</option>
                </select>
              </div>
              <div className="form-group">
                <label>Best Before Date</label>
                <input type="date" value={formData.best_before_date} onChange={(e) => setFormData(prev => ({ ...prev, best_before_date: e.target.value }))} />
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
function ShoppingListTab({ shoppingList, loading, generateShoppingList, mealPlan, recipes, onOpenRecipe }) {
  const [checkedItems, setCheckedItems] = useState({});

  // Group by category for display
  const groupedItems = shoppingList.reduce((acc, item) => {
    const category = item.category || 'Other';
    if (!acc[category]) acc[category] = [];
    acc[category].push(item);
    return acc;
  }, {});

  // Reset checklist when a new shopping list is generated
  useEffect(() => {
    setCheckedItems({});
  }, [shoppingList]);

  const toggleItem = (category, index) => {
    const key = `${category}-${index}`;
    setCheckedItems(prev => ({
      ...prev,
      [key]: !prev[key]
    }));
  };

  // Try to find a recipe linked to this shopping item via ingredient name
  const findRelatedRecipe = (itemName) => {
    if (!recipes || !mealPlan) return null;
    const lowerName = itemName.toLowerCase();

    // Limit search to recipes used in the current week's meal plan
    const usedRecipeIds = new Set(Object.values(mealPlan.meals || {}));
    const usedRecipes = recipes.filter(r => usedRecipeIds.has(r.recipe_id));

    for (const r of usedRecipes) {
      if (!r.ingredients) continue;
      const match = r.ingredients.find(ing => (ing.name || '').toLowerCase().includes(lowerName));
      if (match) return r;
    }
    return null;
  };

  return (
    <div className="shopping-content">
      <div className="shopping-header">
        <h2 className="heading-3">🛒 Shopping List</h2>
        <button onClick={generateShoppingList} className="btn-primary" disabled={loading}>
          {loading ? 'Generating...' : 'Generate List'}
        </button>
      </div>

      {shoppingList.length === 0 ? (
        <div className="empty-state">
          <p className="body-large">No shopping list yet.</p>
          <p className="body-medium">Plan your week's dinners and click "Generate List"</p>
        </div>
      ) : (
        <div className="shopping-list">
          {Object.entries(groupedItems).map(([category, items]) => (
            <div key={category} className="shopping-category">
              <h3 className="heading-4">{category}</h3>
              <ul className="shopping-items">
                {items.map((item, idx) => {
                  const key = `${category}-${idx}`;
                  const checked = !!checkedItems[key];
                  const relatedRecipe = findRelatedRecipe(item.name);
                  return (
                    <li
                      key={key}
                      className={`shopping-item ${checked ? 'checked' : ''}`}
                      onClick={() => toggleItem(category, idx)}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          e.stopPropagation();
                          toggleItem(category, idx);
                        }}
                        className="shopping-checkbox"
                      />
                      <div className="shopping-item-text">
                        <span className="item-name">{item.name}</span>
                        <span className="item-quantity">{item.quantity}</span>
                        {item.note && <span className="item-note">{item.note}</span>}
                        {relatedRecipe && (
                          <button
                            type="button"
                            className="btn-link view-recipe-link"
                            onClick={(e) => {
                              e.stopPropagation();
                              onOpenRecipe(relatedRecipe);
                            }}
                          >
                            View recipe
                          </button>
                        )}
                      </div>
                    </li>
                  );
                })}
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
  
  if (location.hash?.includes('session_id=')) {
    return <AuthCallback />;
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

function App() {
  return <Router><AppRouter /></Router>;
}

export default App;