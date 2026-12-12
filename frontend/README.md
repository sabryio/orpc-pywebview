# Frontend

React 19 + TypeScript + Vite for the pywebview desktop shell. The Python backend is reached through the
typed oRPC contract in `src/rpc/contract.ts`; nothing here talks to a network.

```bash
bun install
bun run dev        # Vite dev server in a browser (no Python bridge: api calls will fail)
bun run build      # tsc -b && vite build → ../dist, which main.py loads
bun run typecheck  # tsc -b --noEmit
bun run lint       # oxlint
bun run lint:fix   # oxlint --fix
```

`bun run dev` is useful for layout work only: `window.pywebview` does not exist outside the desktop shell, so
the app stays on the "Starting backend..." screen until pywebview dispatches `pywebviewready`. Build and run
the whole app with `task dev` from the repository root.

See the root [README](../README.md) for the architecture, the RPC protocol and the build graph.
