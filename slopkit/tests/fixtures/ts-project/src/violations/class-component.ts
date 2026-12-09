declare class Component {
  render(): string;
}

export class Widget extends Component {
  render(): string {
    return "widget";
  }
}
