import { describe, expect, it } from "vitest";
import { App } from "./App";

describe("Slice 0 frontend shell", () => {
  it("renders the runtime readiness message", () => {
    const element = App();

    expect(element.props.children[1].props.children).toBe("Slice 0 runtime is ready.");
  });
});
