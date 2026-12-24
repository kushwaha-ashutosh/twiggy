import { describe, expect, it } from "vitest";
import { App } from "./App";
import { AuthProvider } from "./auth/AuthProvider";

describe("Stage 2A frontend shell", () => {
  it("wraps routes in the authentication context", () => {
    const element = App();

    expect(element.type).toBe(AuthProvider);
  });
});
