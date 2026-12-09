import { Component, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

// Plain markup and inline styles, so it still shows if the UI kit itself fails
// (frontend/0003). React logs the caught error to the console itself.
export class ErrorBoundary extends Component<Props, State> {
  override state: State = { error: null };

  static getDerivedStateFromError(error: unknown): State {
    return { error: error instanceof Error ? error : new Error(String(error)) };
  }

  override render() {
    const { error } = this.state;
    if (!error) {
      return this.props.children;
    }
    return (
      <main
        role="alert"
        style={{ padding: "2rem", fontFamily: "system-ui, sans-serif" }}
      >
        <h1 style={{ marginTop: 0 }}>Something went wrong in the UI</h1>
        <p>{error.message}</p>
        <pre style={{ whiteSpace: "pre-wrap", fontSize: "0.8rem" }}>
          {error.stack}
        </pre>
      </main>
    );
  }
}
