import { useState, useEffect } from "react";
import "./App.css";
import {
  fibonacciResponseSchema,
  messageResponseSchema,
  notificationResponseSchema,
  rustInfoSchema,
  statisticsResponseSchema,
  systemInfoSchema,
  textAnalysisResponseSchema,
} from "./schemas";

// pywebview returns JS objects (converted from Python dicts).
// We validate every response with Zod at the call site.
declare global {
  interface Window {
    pywebview?: {
      api: {
        get_message: () => Promise<unknown>;
        analyze_text: (text: string) => Promise<unknown>;
        calculate_fibonacci: (n: number) => Promise<unknown>;
        calculate_stats: (numbers: number[]) => Promise<unknown>;
        get_system_info: () => Promise<unknown>;
        get_rust_info: () => Promise<unknown>;
        show_notification: (message: string) => Promise<unknown>;
        close_app: () => Promise<void>;
      };
    };
  }
}

interface BackendInfo {
  backend: string;
  rustAvailable: boolean;
}

function App() {
  const [message, setMessage] = useState("Connecting to Python backend...");
  const [, setCount] = useState(0);
  const [backendInfo, setBackendInfo] = useState<BackendInfo>({
    backend: "Unknown",
    rustAvailable: false,
  });
  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState("");

  const callPython = async () => {
    setLoading(true);
    try {
      const result = messageResponseSchema.parse(
        await window.pywebview!.api.get_message(),
      );
      setMessage(result.message);
      setCount(result.count);
      setBackendInfo((prev) => ({ ...prev, backend: result.backend }));
      if (result.state) {
        setStats(`Rust State: ${JSON.stringify(result.state)}`);
      }
    } catch (error) {
      setMessage(`Error calling Python: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const initializeApp = async () => {
    try {
      const rustInfo = rustInfoSchema.parse(
        await window.pywebview!.api.get_rust_info(),
      );
      setBackendInfo({
        backend: rustInfo.available ? "Rust 🦀" : "Python 🐍",
        rustAvailable: rustInfo.available,
      });
      await callPython();
    } catch (error) {
      setMessage(`Error initializing: ${error}`);
    }
  };

  useEffect(() => {
    const checkPywebview = () => {
      if (window.pywebview) {
        initializeApp();
      } else {
        setTimeout(checkPywebview, 100);
      }
    };
    checkPywebview();
  }, []);

  const testFibonacci = async () => {
    setLoading(true);
    setMessage("Calculating Fibonacci(35)...");
    try {
      const result = fibonacciResponseSchema.parse(
        await window.pywebview!.api.calculate_fibonacci(35),
      );
      setMessage(
        `Fibonacci(35) = ${result.result}\nComputed in ${result.time_ms.toFixed(3)} ms using ${result.backend}`,
      );
      setBackendInfo((prev) => ({ ...prev, backend: result.backend }));
    } catch (error) {
      setMessage(`Error: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const testAnalyze = async () => {
    setLoading(true);
    const text =
      "Hello World from Rust! This is a test of the text analysis function. It counts words, characters, and more.";
    try {
      const result = textAnalysisResponseSchema.parse(
        await window.pywebview!.api.analyze_text(text),
      );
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
      setBackendInfo((prev) => ({ ...prev, backend: result.backend }));
    } catch (error) {
      setMessage(`Error: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const testStats = async () => {
    setLoading(true);
    const numbers = Array.from({ length: 100 }, () => Math.random() * 100);
    try {
      const result = statisticsResponseSchema.parse(
        await window.pywebview!.api.calculate_stats(numbers),
      );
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
      setBackendInfo((prev) => ({ ...prev, backend: result.backend }));
    } catch (error) {
      setMessage(`Error: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const showSystemInfo = async () => {
    setLoading(true);
    try {
      const info = systemInfoSchema.parse(
        await window.pywebview!.api.get_system_info(),
      );
      const rustInfo = rustInfoSchema.parse(
        await window.pywebview!.api.get_rust_info(),
      );

      let text = `System Information\nOS: ${info.os} | Arch: ${info.arch}\n`;
      if (info.python_version) {
        text += `Python: ${info.python_version}\n`;
      }

      if (rustInfo.available && rustInfo.version) {
        text += `\nRust Core\nVersion: ${rustInfo.version.version} | Edition: ${rustInfo.version.rust_edition}`;
      } else {
        text += "\nRust core not available (using pure Python)";
      }

      setMessage(text);
    } catch (error) {
      setMessage(`Error: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const showNotification = async () => {
    try {
      notificationResponseSchema.parse(
        await window.pywebview!.api.show_notification(
          "Hello from React + TypeScript!",
        ),
      );
    } catch (error) {
      console.error("Notification error:", error);
    }
  };

  const closeApp = async () => {
    try {
      await window.pywebview!.api.close_app();
    } catch (error) {
      console.error("Close error:", error);
    }
  };

  return (
    <div className="container">
      <div className="header">
        <h1>🚀 Hello World Desktop App</h1>
        <div className="rust-badge">
          {backendInfo.rustAvailable ? "🦀 Rust Enabled" : "🐍 Python Only"}
        </div>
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
        Current backend: <strong>{backendInfo.backend}</strong>
        <br />
        <small>Check the system tray for the app icon!</small>
      </div>
    </div>
  );
}

export default App;
