import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type DietType, type DishDiscovery, type RestaurantDiscovery } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { AppShell } from "../components/AppShell";
import { CartPanel } from "../components/CartPanel";
import { Icon } from "../components/Icon";
import { OrderPreview } from "../components/OrderPreview";
import { OrderTracker } from "../components/OrderTracker";
import { useCart } from "../hooks/useCart";
import { useOrderTracker } from "../hooks/useOrderTracker";

function DishCard({ dish, onAdd, adding }: { dish: DishDiscovery; onAdd?: (dishId: string) => void; adding: boolean }) {
  return <li className={`dish-card ${dish.eligible ? "" : "dish-card-disabled"}`}><div className="dish-card-main"><div className="dish-bowl" aria-hidden="true">{dish.veg_type === "nonveg" ? "🍗" : dish.veg_type === "egg" ? "🥚" : "🥗"}</div><div><div className="dish-name-row"><strong>{dish.name}</strong>{dish.eligible && <span className="safe-pill">Fits your preferences</span>}</div><p className="muted">₹{dish.price} · {dish.eta_minutes} min · spice {dish.spice_level}/5</p>{!dish.eligible && <p className="dish-disabled-reason">{dish.violations.join(" · ")}</p>}</div></div><div className="dish-card-action">{dish.eligible && onAdd && <button className="add-button" onClick={() => onAdd(dish.dish_id)} disabled={adding}>{adding ? "Adding…" : <><Icon name="plus" size={16} /> Add</>}</button>}</div></li>;
}

function RestaurantCard({ restaurant, onMenu, onAdd, addingDishId }: { restaurant: RestaurantDiscovery; onMenu: (id: string) => void; onAdd: (dishId: string) => void; addingDishId: string }) {
  return <article className="restaurant-card card"><div className="restaurant-cover"><span className="restaurant-cuisine">{restaurant.cuisine}</span><span className={`open-pill ${restaurant.is_open ? "" : "closed"}`}>{restaurant.is_open ? "Open now" : "Closed"}</span></div><div className="restaurant-card-body"><div className="restaurant-heading"><div><h2>{restaurant.name}</h2><p className="muted"><Icon name="pin" size={14} /> {restaurant.city} <span>·</span> <strong className="rating">★ {restaurant.rating}</strong> <span>·</span> ₹{restaurant.price_band} price band</p></div><button className="text-button" onClick={() => onMenu(restaurant.restaurant_id)}>See full menu <Icon name="arrow" size={15} /></button></div><ul className="dish-list">{restaurant.dishes.slice(0, 4).map((dish) => <DishCard key={dish.dish_id} dish={dish} onAdd={onAdd} adding={addingDishId === dish.dish_id} />)}</ul>{restaurant.dishes.length > 4 && <button className="menu-more" onClick={() => onMenu(restaurant.restaurant_id)}>View {restaurant.dishes.length - 4} more dishes</button>}</div></article>;
}

export function Discovery() {
  const { auth } = useAuth();
  const [query, setQuery] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [diet, setDiet] = useState<DietType | "">(auth?.profile.diet ?? "");
  const [budget, setBudget] = useState(String(auth?.profile.budget ?? ""));
  const [maxEta, setMaxEta] = useState("");
  const [restaurants, setRestaurants] = useState<RestaurantDiscovery[]>([]);
  const [menu, setMenu] = useState<{ restaurant: Omit<RestaurantDiscovery, "dishes">; dishes: DishDiscovery[] } | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [addingDishId, setAddingDishId] = useState("");
  const cart = useCart(auth?.token);
  const refreshAfterOrder = useCallback(() => cart.refresh(), [cart.refresh]);
  const orderTracker = useOrderTracker(auth?.token, refreshAfterOrder);

  async function search(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault(); if (!auth) return; setLoading(true); setError(""); setMenu(null);
    try { const result = await api.searchRestaurants(auth.token, { query: query.trim() || undefined, cuisine: cuisine.trim() || undefined, diet: diet || undefined, budget: budget ? Number(budget) : undefined, max_eta_minutes: maxEta ? Number(maxEta) : undefined }); setRestaurants(result.restaurants); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to search restaurants."); }
    finally { setLoading(false); }
  }
  useEffect(() => { void search(); }, [auth]);
  async function openMenu(restaurantId: string) { if (!auth) return; setError(""); try { setMenu(await api.getMenu(auth.token, restaurantId)); } catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to load the menu."); } }
  async function addDish(dishId: string) { setAddingDishId(dishId); await cart.mutate({ operation: "add", dish_id: dishId }); setAddingDishId(""); }
  if (!auth) return null;
  return <AppShell activePath="/">
    <div className="page-heading discovery-heading"><div><p className="eyebrow">Discover</p><h1>Find your next favourite.</h1><p className="page-subtitle">Thoughtful picks in {auth.profile.city}, matched to your preferences.</p></div><div className="preference-chip"><span className="status-dot-small" />{auth.profile.diet === "veg" ? "Vegetarian" : auth.profile.diet} · ₹{auth.profile.budget}</div></div>
    <div className="discovery-layout"><div className="discovery-main">
      <form className="search-panel card" onSubmit={search}><div className="search-row"><label className="search-field"><Icon name="compass" size={18} /><span className="sr-only">Search</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search dishes, restaurants or cuisines" /></label><button className="search-submit" type="submit" disabled={loading}>{loading ? "Searching…" : "Search"}<Icon name="arrow" size={16} /></button></div><div className="filter-row"><label>Cuisine<input value={cuisine} onChange={(event) => setCuisine(event.target.value)} placeholder="Any cuisine" /></label><label>Diet<select value={diet} onChange={(event) => setDiet(event.target.value as DietType | "")}><option value="">Profile default</option><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label><label>Budget<input type="number" min="1" step="1" value={budget} onChange={(event) => setBudget(event.target.value)} placeholder="₹800" /></label><label>Max delivery ETA (minutes)<input type="number" min="1" step="1" value={maxEta} onChange={(event) => setMaxEta(event.target.value)} placeholder="30" /></label></div></form>
      {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
      {menu ? <section className="menu-panel card"><div className="panel-heading"><div className="panel-heading-icon"><Icon name="compass" size={18} /></div><div><p className="eyebrow">Full menu</p><h2>{menu.restaurant.name}</h2><p className="muted">{menu.restaurant.cuisine} · ★ {menu.restaurant.rating} · {menu.restaurant.is_open ? "Open now" : "Currently closed"}</p></div><button className="text-button" onClick={() => setMenu(null)}>Close menu</button></div><ul className="dish-list">{menu.dishes.map((dish) => <DishCard key={dish.dish_id} dish={dish} onAdd={addDish} adding={addingDishId === dish.dish_id} />)}</ul></section> : <section className="results" aria-live="polite"><div className="results-heading"><strong>{loading ? "Finding thoughtful picks…" : `${restaurants.length} ${restaurants.length === 1 ? "restaurant" : "restaurants"}`}</strong><span className="muted">Showing meals that respect your profile</span></div>{restaurants.length ? restaurants.map((restaurant) => <RestaurantCard key={restaurant.restaurant_id} restaurant={restaurant} onMenu={openMenu} onAdd={addDish} addingDishId={addingDishId} />) : !loading && <div className="empty-state card"><span className="empty-state-mark">⌁</span><h2>No matching meals yet</h2><p className="muted">Try a broader search or adjust your budget. Genie can help you find a good fit.</p><button className="secondary" onClick={() => { setQuery(""); setCuisine(""); void search(); }}>Clear filters</button></div>}</section>}
    </div><aside className="context-column"><CartPanel cart={cart.cart} loading={cart.loading} error={cart.error} onSetQuantity={(dishId, quantity) => { void cart.mutate({ operation: "set", dish_id: dishId, quantity }); }} onRemove={(dishId) => { void cart.mutate({ operation: "remove", dish_id: dishId }); }} onClear={() => { void cart.clear(); }} onPreview={() => { void orderTracker.previewCart(); }} /><OrderPreview preview={orderTracker.preview} loading={orderTracker.loading} error={orderTracker.error} highValueApprovalRequired={orderTracker.highValueApprovalRequired} onPlace={(highValueApproved) => { void orderTracker.placeOrder(highValueApproved); }} /><OrderTracker order={orderTracker.order} loading={orderTracker.loading} error={orderTracker.error} onCancel={() => { void orderTracker.cancel(); }} /></aside></div>
  </AppShell>;
}
