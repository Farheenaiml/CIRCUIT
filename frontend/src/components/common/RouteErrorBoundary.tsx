import { Component, type ReactNode } from "react";
import { ErrorState } from "./ErrorState";

export class RouteErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  render() {
    if (!this.state.error) return this.props.children;
    const chunk = /dynamically imported module|Failed to fetch|Loading chunk/i.test(this.state.error.message);
    return (
      <div data-testid="route-error">
        <ErrorState error={this.state.error} title={chunk ? "This page could not be loaded" : "Something went wrong on this page"}
          onRetry={() => (chunk ? window.location.reload() : this.setState({ error: null }))} />
      </div>
    );
  }
}
