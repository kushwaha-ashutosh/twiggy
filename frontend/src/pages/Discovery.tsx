import { FormEvent, useEffect, useState } from "react";
import {
  api,
  type DietType,
  type DishDiscovery,
  type RestaurantDiscovery,
} from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { CartPanel } from "../components/CartPanel";
import { OrderPreview } from "../components/OrderPreview";
import { OrderTracker } from "../components/OrderTracker";
import { useCart } from "../hooks/useCart";
import { useOrderTracker } from "../hooks/useOrderTracker";

function navigate(path: string) {
  window.history.pushState({}, "", path);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

function DishCard({ dish, onAdd, adding }: { dish: DishDiscovery; onAdd?: (dishId: string) => void; adding: boolean }) {
  return (
    <li className={dish.eligible ? "dish" : "dish dish-disabled"}>
      <div>
        <strong>{dish.name}</strong>
        <span className="muted"> · ₹{dish.price} · {dish.eta_minutes} min</span>
      </div>
      <div className="dish-actions">
        <span className="muted">
          {dish.eligible ? `spice ${dish.spice_level}/5 · ${dish.veg_type}` : dish.violations.join(", ")}
        </span>
        {dish.eligible && onAdd && <button onClick={() => onAdd(dish.dish_id)} disabled={adding}>Add</button>}
      </div>
    </li>
  );
}

function RestaurantCard({ restaurant, onMenu, onAdd, addingDishId }: { restaurant: RestaurantDiscovery; onMenu: (id: string) => void; onAdd: (dishId: string) => void; addingDishId: string }) {
  return (
    <article className="card restaurant-card">
      <div className="topbar">
        <div>
          <p className="eyebrow">{restaurant.cuisine}</p>
          <h2>{restaurant.name}</h2>
          <p className="muted">{restaurant.city} · rating {restaurant.rating} · ₹ band {restaurant.price_band}</p>
        </div>
        <button className="secondary" onClick={() => onMenu(restaurant.restaurant_id)}>Full menu</button>
      </div>
      <ul className="dish-list">{restaurant.dishes.map((dish) => <DishCard key={dish.dish_id} dish={dish} onAdd={onAdd} adding={addingDishId === dish.dish_id} />)}</ul>
    </article>
  );
}

export function Discovery() {
  const { auth } = useAuth();
  const [query, setQuery] = useState("");
  const [diet, setDiet] = useState<DietType | "">(auth?.profile.diet ?? "");
  const [budget, setBudget] = useState(String(auth?.profile.budget ?? ""));
  const [restaurants, setRestaurants] = useState<RestaurantDiscovery[]>([]);
  const [menu, setMenu] = useState<{ restaurant: Omit<RestaurantDiscovery, "dishes">; dishes: DishDiscovery[] } | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [addingDishId, setAddingDishId] = useState("");
  const { cart, loading: cartLoading, error: cartError, mutate, clear } = useCart(auth?.token);
  const orderTracker = useOrderTracker(auth?.token);

  async function search(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    if (!auth) return;
    setLoading(true);
    setError("");
    setMenu(null);
    try {
      const result = await api.searchRestaurants(auth.token, {
        query: query.trim() || undefined,
        diet: diet || undefined,
        budget: budget ? Number(budget) : undefined,
      });
      setRestaurants(result.restaurants);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to search restaurants.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void search(); }, [auth]);

  async function openMenu(restaurantId: string) {
    if (!auth) return;
    setError("");
    try {
      setMenu(await api.getMenu(auth.token, restaurantId));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load the menu.");
    }
  }

  async function addDish(dishId: string) {
    setAddingDishId(dishId);
    await mutate({ operation: "add", dish_id: dishId });
    setAddingDishId("");
  }

  if (!auth) return null;
  return (
    <main className="shell discovery-shell">
      <header className="topbar">
        <div><p className="eyebrow">Twiggy Genie</p><h1>Discover food</h1></div>
        <div className="topbar-actions"><button className="secondary" onClick={() => navigate("/genie")}>Genie</button><button className="secondary" onClick={() => navigate("/profile")}>Profile</button></div>
      </header>
      <form className="card search-panel" onSubmit={search}>
        <label>Search dishes or restaurants<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Try dosa" /></label>
        <div className="two-column">
          <label>Diet<select value={diet} onChange={(event) => setDiet(event.target.value as DietType | "")}><option value="">Profile default</option><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
          <label>Budget (INR)<input type="number" min="1" step="0.01" value={budget} onChange={(event) => setBudget(event.target.value)} /></label>
        </div>
        <button type="submit" disabled={loading}>{loading ? "Searching…" : "Search restaurants"}</button>
      </form>
      {error && <p className="error">{error}</p>}
      <CartPanel
        cart={cart}
        loading={cartLoading}
        error={cartError}
        onSetQuantity={(dishId, quantity) => { void mutate({ operation: "set", dish_id: dishId, quantity }); }}
        onRemove={(dishId) => { void mutate({ operation: "remove", dish_id: dishId }); }}
        onClear={() => { void clear(); }}
        onPreview={() => { void orderTracker.previewCart(); }}
      />
      <OrderPreview
        preview={orderTracker.preview}
        loading={orderTracker.loading}
        error={orderTracker.error}
        highValueApprovalRequired={orderTracker.highValueApprovalRequired}
        onPlace={(highValueApproved) => { void orderTracker.placeOrder(highValueApproved); }}
      />
      <OrderTracker
        order={orderTracker.order}
        loading={orderTracker.loading}
        error={orderTracker.error}
        onCancel={() => { void orderTracker.cancel(); }}
      />
      {menu && <section className="card menu-panel"><div className="topbar"><div><p className="eyebrow">Menu</p><h2>{menu.restaurant.name}</h2></div><button className="secondary" onClick={() => setMenu(null)}>Close</button></div><ul className="dish-list">{menu.dishes.map((dish) => <DishCard key={dish.dish_id} dish={dish} onAdd={addDish} adding={addingDishId === dish.dish_id} />)}</ul></section>}
      {!menu && <section className="results" aria-live="polite">{restaurants.length ? restaurants.map((restaurant) => <RestaurantCard key={restaurant.restaurant_id} restaurant={restaurant} onMenu={openMenu} onAdd={addDish} addingDishId={addingDishId} />) : !loading && <div className="card"><p>No matching restaurants found.</p></div>}</section>}
    </main>
  );
}
