import { Component, ErrorInfo, ReactNode } from 'react';
import { AlertTriangle, RefreshCw, Home } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
    errorInfo: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error, errorInfo: null };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error caught by ErrorBoundary:', error, errorInfo);
    this.setState({ error, errorInfo });
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-[400px] flex items-center justify-center p-6">
          <div className="max-w-lg w-full bg-surface border border-danger/40 rounded-lg p-6 shadow-lg space-y-4 text-text">
            <div className="flex items-center space-x-3 text-danger">
              <AlertTriangle className="w-6 h-6 flex-shrink-0" />
              <h2 className="text-base font-bold">
                {this.props.fallbackTitle || 'A rendering error occurred'}
              </h2>
            </div>
            <p className="text-xs text-text-muted">
              The application encountered an unexpected issue while rendering this view.
            </p>
            {this.state.error && (
              <pre className="p-3 bg-surface-raised border border-border rounded text-[11px] font-mono text-danger overflow-x-auto max-h-40 whitespace-pre-wrap">
                {this.state.error.message || String(this.state.error)}
              </pre>
            )}
            <div className="flex items-center space-x-3 pt-2">
              <button
                onClick={() => window.location.reload()}
                className="px-3 py-1.5 rounded bg-primary text-primary-contrast text-xs font-medium hover:bg-primary-hover flex items-center space-x-1.5 transition-colors"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Reload Page</span>
              </button>
              <button
                onClick={() => {
                  window.location.href = '/';
                }}
                className="px-3 py-1.5 rounded bg-surface border border-border text-xs font-medium text-text hover:bg-surface-raised flex items-center space-x-1.5 transition-colors"
              >
                <Home className="w-3.5 h-3.5" />
                <span>Return to Home</span>
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
