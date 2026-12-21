/**
 * Catches a screen that crashes while drawing (a bug, or data of an unexpected shape) and
 * shows "Something went wrong" with a reload button, instead of a blank page. Wraps the
 * routes in App.tsx, so the menu stays usable; moving to another page clears the error
 * (`resetKey` is the current path).
 */
import { Component, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

interface Props {
  resetKey: string;
  children: ReactNode;
}

interface State {
  failed: boolean;
}

function Fallback() {
  const { t } = useTranslation();
  return (
    <div role="alert" className="stack">
      <p>{t("errors.unknown")}</p>
      <div className="buttons">
        <button type="button" onClick={() => window.location.reload()}>
          {t("errors.reload")}
        </button>
      </div>
    </div>
  );
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: unknown): void {
    console.error("A screen crashed", error);
  }

  componentDidUpdate(previous: Props): void {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) {
      this.setState({ failed: false }); // another page: try drawing again
    }
  }

  render(): ReactNode {
    return this.state.failed ? <Fallback /> : this.props.children;
  }
}
