import { useEffect, useEffectEvent, useRef, useState } from "react";
import "./App.css";
import { client } from "./rpc";
import { onStateChange, readState } from "./pywebview-state";
import {
  useAnalyzeText,
  useCalculateFibonacci,
  useCalculateStats,
  useCloseApp,
  useGetMessage,
  useIncrementCounter,
  useRustInfo,
  useShowNotification,
  useSystemInfo,
} from "./queries";

function App() {
  const [message, setMessage] = useState("Connecting to Python backend...");
  const [stats, setStats] = useState("");
  const [counter, setCounter] = useState<number | null>(null);
  const [serverTime, setServerTime] = useState(() =>
    String(readState("server_time") ?? ""),
  );
  const initialized = useRef(false);

  const rustInfoQuery = useRustInfo();
  const systemInfoQuery = useSystemInfo();

  const getMessageMutation = useGetMessage();
  const incrementCounterMutation = useIncrementCounter();
  const analyzeMutation = useAnalyzeText();
  const fibonacciMutation = useCalculateFibonacci();
  const statsMutation = useCalculateStats();
  const notificationMutation = useShowNotification();
  const closeMutation = useCloseApp();

  const loading =
    getMessageMutation.isPending ||
    incrementCounterMutation.isPending ||
    analyzeMutation.isPending ||
    fibonacciMutation.isPending ||
    statsMutation.isPending;

  const rustAvailable = rustInfoQuery.data?.available ?? false;
  const backendLabel = rustAvailable ? "Rust 🦀" : "Python 🐍";

  // Shared sink for backend state snapshots: both the read-only greeting
  // and the counter increment return one, and the Rust State line should
  // track whichever endpoint answered last — without a page refresh.
  const applyBackendState = (
    state: Record<string, unknown> | null | undefined,
  ) => {
    if (state) setStats(`Rust State: ${JSON.stringify(state)}`);
  };

  // Auto-fetch greeting after Rust info is available.
  // The mutate call is wrapped in useEffectEvent so it reads the latest
  // mutation object without being a dependency of the effect.
  const initializeGreeting = useEffectEvent(() => {
    getMessageMutation.mutate(undefined, {
      onSuccess: (result) => {
        setMessage(result.message);
        applyBackendState(result.state);
      },
      onError: (error) => setMessage(`Error calling Python: ${error}`),
    });
  });

  // ── Push sinks — wrapped in useEffectEvent so the subscription effects
  // below stay dependency-free while always calling the latest handler.
  const receiveServerTime = useEffectEvent((value: unknown) =>
    setServerTime(String(value ?? "")),
  );
  const receiveCounter = useEffectEvent((value: number) => setCounter(value));

  useEffect(() => {
    if (rustInfoQuery.isSuccess && !initialized.current) {
      initialized.current = true;
      initializeGreeting();
    }
  }, [rustInfoQuery.isSuccess]);

  // ── State push — server_time. Non-RPC: Python assigns
  // window.state.server_time every second via push_state(); subscribe with
  // the shared state module. Any value pushed before mount is seeded by the
  // useState initializer above.
  useEffect(() => onStateChange("server_time", receiveServerTime), []);

  // ── Live counter — oRPC async iterable, consumed like the hello app's
  // count() stream. Python yields the new value on every backend increment;
  // aborting the controller makes the link call sub_cancel on unmount.
  const counterAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    counterAbortRef.current = abort;
    let stopped = false;

    const consume = async () => {
      try {
        const stream = await client.watch_counter(undefined, {
          signal: abort.signal,
        });
        for await (const value of stream) {
          if (stopped || abort.signal.aborted) break;
          receiveCounter(value);
        }
      } catch {
        // stream aborted on unmount — nothing to surface
      }
    };
    consume();

    return () => {
      stopped = true;
      abort.abort();
      counterAbortRef.current = null;
    };
  }, []);

  const callPython = () => {
    getMessageMutation.mutate(undefined, {
      onSuccess: (result) => {
        setMessage(result.message);
        applyBackendState(result.state);
      },
      onError: (error) => setMessage(`Error calling Python: ${error}`),
    });
  };

  const incrementCounter = () => {
    incrementCounterMutation.mutate(undefined, {
      onSuccess: (result) => {
        setMessage(
          `Counter incremented to ${result.count} via ${result.backend}`,
        );
        // Badge updates arrive through the watch_counter stream; refresh
        // the Rust State line from the post-increment snapshot.
        applyBackendState(result.state);
      },
      onError: (error) => setMessage(`Error: ${error}`),
    });
  };

  const testFibonacci = () => {
    setMessage("Calculating Fibonacci(35)...");
    fibonacciMutation.mutate(
      { n: 35 },
      {
        onSuccess: (result) => {
          setMessage(
            `Fibonacci(35) = ${result.result}\nComputed in ${result.time_ms.toFixed(3)} ms using ${result.backend}`,
          );
        },
        onError: (error) => setMessage(`Error: ${error}`),
      },
    );
  };

  const testAnalyze = () => {
    const text =
      "Hello World from Rust! This is a test of the text analysis function. It counts words, characters, and more.";
    analyzeMutation.mutate(
      { text },
      {
        onSuccess: (result) => {
          const a = result.analysis;
          const extra =
            a.unique_words !== undefined && a.avg_word_length !== undefined
              ? `\nUnique words: ${a.unique_words} | Avg word length: ${a.avg_word_length.toFixed(2)}`
              : "";
          setMessage(
            `Text Analysis (${result.backend})\n` +
              `Characters: ${a.characters} | Words: ${a.words} | Lines: ${a.lines}` +
              extra,
          );
        },
        onError: (error) => setMessage(`Error: ${error}`),
      },
    );
  };

  const testStats = () => {
    const numbers = Array.from({ length: 100 }, () => Math.random() * 100);
    statsMutation.mutate(
      { numbers },
      {
        onSuccess: (result) => {
          const s = result.stats;
          const extra =
            s.min !== undefined && s.max !== undefined
              ? `\nMin: ${s.min.toFixed(2)} | Max: ${s.max.toFixed(2)}`
              : "";
          setMessage(
            `Statistics of 100 random numbers (${result.backend})\n` +
              `Mean: ${s.mean.toFixed(2)} | Std Dev: ${s.stdev.toFixed(2)}` +
              extra,
          );
        },
        onError: (error) => setMessage(`Error: ${error}`),
      },
    );
  };

  const showSystemInfo = async () => {
    try {
      const sysResult = await systemInfoQuery.refetch();
      const info = sysResult.data;
      const rustInfo = rustInfoQuery.data;

      if (!info) {
        setMessage("Error: Could not load system info");
        return;
      }

      let text = `System Information\nOS: ${info.os} | Arch: ${info.arch}`;
      if (info.python_version) {
        text += `\nPython: ${info.python_version}`;
      }
      if (rustInfo?.available && rustInfo.version) {
        text += `\nRust Core\nVersion: ${rustInfo.version.version} | Edition: ${rustInfo.version.rust_edition}`;
      } else {
        text += "\nRust core not available (using pure Python)";
      }
      setMessage(text);
    } catch (error) {
      setMessage(`Error: ${error}`);
    }
  };

  const showNotification = () => {
    notificationMutation.mutate(
      { message: "Hello from React + TypeScript!" },
      {
        onError: (error) => console.error("Notification error:", error),
      },
    );
  };

  const closeApp = () => {
    closeMutation.mutate(undefined, {
      onError: (error) => console.error("Close error:", error),
    });
  };

  if (rustInfoQuery.isError) {
    return (
      <div className="container">
        <div className="message">
          <pre>Error initializing: {String(rustInfoQuery.error)}</pre>
        </div>
      </div>
    );
  }

  return (
    <div className="container">
      <div className="header">
        <h1>🚀 Hello World Desktop App</h1>
        <div className="rust-badge">
          {rustAvailable ? "🦀 Rust Enabled" : "🐍 Python Only"}
        </div>
        {counter !== null && (
          <div className="rust-badge">Clicks: {counter}</div>
        )}
        {serverTime && (
          <div className="rust-badge time-badge">🕐 {serverTime}</div>
        )}
      </div>

      <div className="message">
        <pre>{message}</pre>
      </div>

      <div className="button-grid">
        <button onClick={callPython} disabled={loading}>
          📞 Call Backend
        </button>
        <button onClick={incrementCounter} disabled={loading}>
          ➕ Increment Counter
        </button>
        <button onClick={testFibonacci} disabled={loading}>
          🔢 Fibonacci(35)
        </button>
        <button onClick={testAnalyze} disabled={loading}>
          📊 Analyze Text
        </button>
        <button onClick={testStats} disabled={loading}>
          📈 Statistics
        </button>
        <button onClick={showSystemInfo} disabled={loading}>
          💻 System Info
        </button>
        <button onClick={showNotification} disabled={loading}>
          🔔 Notification
        </button>
        <button onClick={closeApp} disabled={loading} className="danger">
          ❌ Close App
        </button>
      </div>

      {stats && (
        <div className="stats">
          <code>{stats}</code>
        </div>
      )}

      <div className="info">
        <strong>Architecture:</strong> React + TypeScript + Vite + Python + Rust
        (PyO3)
        <br />
        Current backend: <strong>{backendLabel}</strong>
        <br />
        <small>Check the system tray for the app icon!</small>
      </div>
    </div>
  );
}

export default App;
