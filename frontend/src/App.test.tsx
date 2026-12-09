import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { App } from "./App.tsx";

describe("App", () => {
  it("shows the placeholder page", () => {
    render(<App />);

    expect(
      screen.getByRole("heading", { level: 1, name: "ai-trading-engine" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Not connected to an engine yet."),
    ).toBeInTheDocument();
  });
});
