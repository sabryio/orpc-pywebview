import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "./index.css";
import App from "./App.tsx";

// Desktop app: no window-focus or reconnect refetching (not a web app).
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      retry: 1,
    },
    mutations: {
      retry: 0,
    },
  },
});

/**
 * Wait for pywebview to inject the JS API.
 *
 * pywebview dispatches a `pywebviewready` CustomEvent on window once
 * window.pywebview.api is available. If the API was already injected
 * before React mounted (common in the built exe), the initial state
 * check catches it.
 */
function usePywebViewReady() {
  const [ready, setReady] = useState(() => !!window.pywebview?.api);

  useEffect(() => {
    if (ready) return;
    const handler = () => setReady(true);
    window.addEventListener("pywebviewready", handler);
    return () => window.removeEventListener("pywebviewready", handler);
  }, [ready]);

  return ready;
}

// oxlint-disable-next-line react/only-export-components
function AppRoot() {
  const ready = usePywebViewReady();

  if (!ready) {
    return (
      <div className="container">
        <div className="message">
          <pre>Starting backend...</pre>
        </div>
      </div>
    );
  }

  return <App />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AppRoot />
    </QueryClientProvider>
  </StrictMode>,
);
