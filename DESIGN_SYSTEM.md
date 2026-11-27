# ChurnIQ — Design System

## Color Tokens (`globals.css`)
- **Surfaces**: `--background`, `--card`, `--muted`, `--border` (light and `.dark` themes).
- **Semantic Accents**:
  - Primary actions: Blue (`--primary`)
  - Positive / Retained / Healthy: Emerald (`emerald-600`)
  - Warnings / Medium Risk: Amber (`amber-500`)
  - Critical Risk / Errors: Rose (`rose-600`)

## Core Reusable Components (`frontend/src/components/`)
- `ui.tsx`: `Card`, `Badge`, `RiskBadge`, `Button` (with `loading` spinner & `active:scale-[0.98]`), `Skeleton`, `EmptyState`, `ErrorBanner`, `DisclaimerBanner`, `RiskGauge`.
- `echarts-box.tsx`: Standardized Apache ECharts container with PNG export, fullscreen toggle, resize observer, and accessible `role="img"` labels.
- `data-table.tsx`: TanStack Table wrapper with column visibility menu, sorting, and sticky headers.
- `command-palette.tsx`: Global `Ctrl+K` / `Cmd+K` keyboard navigation palette.
- `animated-counter.tsx`: Framer Motion `useReducedMotion()`-aware KPI counter.
