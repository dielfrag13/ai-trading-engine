import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Testing Library only cleans up on its own when Vitest's globals are on, and they are off.
afterEach(() => {
  cleanup();
});
