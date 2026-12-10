declare class Component {
  render(): string;
}

// React has no hook for catching render errors, so an error boundary has to be a class.
export class ErrorBoundary extends Component {
  failed = false;

  componentDidCatch(error: Error): void {
    this.failed = error.message !== "";
  }

  render(): string {
    return this.failed ? "failed" : "ok";
  }
}
