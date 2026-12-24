export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export type Profile = {
  user_id: string;
  address: string;
  city: string;
  lat: number;
  lng: number;
  is_estimated: boolean;
  diet: DietType;
  allergens: string[];
  budget: number;
  profile_version: number;
  updated_at: string;
};

export type AuthResponse = {
  token: string;
  user_id: string;
  email: string;
  profile: Profile;
};

export type RegistrationRequest = {
  email: string;
  password: string;
  address: string;
  city: string;
  lat?: number;
  lng?: number;
  use_city_center: boolean;
  diet: DietType;
  allergens: string[];
  budget: number;
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  const payload = (await response.json().catch(() => ({}))) as {
    error?: { code?: string; message?: string };
  };
  if (!response.ok) {
    throw new ApiError(
      response.status,
      payload.error?.code ?? "HTTP_ERROR",
      payload.error?.message ?? "The request could not be completed.",
    );
  }
  return payload as T;
}

export const api = {
  signup(payload: RegistrationRequest) {
    return request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(email: string, password: string) {
    return request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  getProfile(token: string) {
    return request<Profile>("/api/profile", {}, token);
  },
  updateProfile(token: string, payload: Partial<Profile> & { allergens?: string[] }) {
    const allowed = {
      address: payload.address,
      city: payload.city,
      diet: payload.diet,
      allergens: payload.allergens,
      budget: payload.budget,
    };
    return request<Profile>("/api/profile", {
      method: "PATCH",
      body: JSON.stringify(
        Object.fromEntries(Object.entries(allowed).filter(([, value]) => value !== undefined)),
      ),
    }, token);
  },
};
