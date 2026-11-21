import { useEffect, useEffectEvent, useRef, useState } from "react";
import "./App.css";
import {
  useAnalyzeText,
  useCalculateFibonacci,
  useCalculateStats,
  useCloseApp,
  useGetMessage,
  usePywebViewState,
  useRustInfo,
  useShowNotification,
  useSystemInfo,
} from "./queries";

function App() {
  const [message, setMessage] = useState("Connecting to Python backend...");
  const [stats, setStats] = useState("");
  const initialized = useRef(false);

  const rustInfoQuery = useRustInfo();
  const systemInfoQuery = useSystemInfo();
  const pywebViewState = usePywebViewState();

  const getMessageMutation = useGetMessage();
  const analyzeMutation = useAnalyzeText();
  const fibonacciMutation = useCalculateFibonacci();
  const statsMutation = useCalculateStats();
  const notificationMutation = useShowNotification();
  const closeMutation = useCloseApp();

  const loading =
    getMessageMutation.isPending ||
    analyzeMutation.isPending ||
    fibonacciMutation.isPending ||
    statsMutation.isPending;

  const rustAvailable = rustInfoQuery.data?.available ?? false;
  const backendLabel = rustAvailable ? "Rust 🦀" : "Python 🐍";

  // Auto-fetch greeting after Rust info is available.
  // The mutate call is wrapped in useEffectEvent so it reads the latest
  // mutation object without being a dependency of the effect.
  const initializeGreeting = useEffectEvent(() => {
    getMessageMutation.mutate(undefined, {
      onSuccess: (result) => {
        setMessage(result.message);
        if (result.state) {
          setStats(`Rust State: ${JSON.stringify(result.state)}`);
        }
      },
      onError: (error) => setMessage(`Error calling Python: ${error}`),
    });
  });

  useEffect(() => {
    if (rustInfoQuery.isSuccess && !initialized.current) {
      initialized.current = true;
      initializeGreeting();
    }
  }, [rustInfoQuery.isSuccess]);

  const callPython = () => {
    getMessageMutation.mutate(undefined, {
      onSuccess: (result) => {
        setMessage(result.message);
        if (result.state) {
          setStats(`Rust State: ${JSON.stringify(result.state)}`);
        }
      },
      onError: (error) => setMessage(`Error calling Python: ${error}`),
    });
  };

  const testFibonacci = () => {
    setMessage("Calculating Fibonacci(35)...");
    fibonacciMutation.mutate(35, {
      onSuccess: (result) => {
        setMessage(
          `Fibonacci(35) = ${result.result}\nComputed in ${result.time_ms.toFixed(3)} ms using ${result.backend}`,
        );
      },
      onError: (error) => setMessage(`Error: ${error}`),
    });
  };

  const testAnalyze = () => {
    const text =
      "Hello World from Rust! This is a test of the text analysis function. It counts words, characters, and more.";
    analyzeMutation.mutate(text, {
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
    });
  };

  const testStats = () => {
    const numbers = Array.from({ length: 100 }, () => Math.random() * 100);
    statsMutation.mutate(numbers, {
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
    });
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
    notificationMutation.mutate("Hello from React + TypeScript!", {
      onError: (error) => console.error("Notification error:", error),
    });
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
        {pywebViewState.counter !== undefined && (
          <div className="rust-badge">
            Clicks: {String(pywebViewState.counter)}
          </div>
        )}
      </div>

      <div className="message">
        <pre>{message}</pre>
      </div>

      <div className="button-grid">
        <button onClick={callPython} disabled={loading}>
          📞 Call Backend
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
