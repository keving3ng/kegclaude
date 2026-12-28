declare class Component {
  render(): string;
}

export class ErrorBoundary extends Component {
  failed = false;

  componentDidCatch(error: Error): void {
    this.failed = error.message !== "";
  }

  render(): string {
    return this.failed ? "failed" : "ok";
  }
}
