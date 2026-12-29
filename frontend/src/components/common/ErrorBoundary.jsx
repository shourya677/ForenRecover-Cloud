import { Component } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)

    this.state = {
      hasError: false,
    }
  }

  static getDerivedStateFromError() {
    return {
      hasError: true,
    }
  }

  componentDidCatch(error, info) {
    if (import.meta.env.DEV) {
      console.error(
        'ForenRecover rendering failure:',
        error,
        info.componentStack,
      )
    }
  }

  render() {
    if (!this.state.hasError) {
      return this.props.children
    }

    return (
      <section
        className="panel application-failure"
        role="alert"
      >
        <AlertTriangle size={36} />

        <h2>Application rendering error</h2>

        <p>
          An unexpected interface error occurred.
          Reload the application to continue.
        </p>

        <button
          className="primary-button"
          onClick={() => window.location.reload()}
        >
          <RefreshCw size={17} />
          Reload application
        </button>
      </section>
    )
  }
}
