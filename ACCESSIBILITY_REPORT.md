# ChurnIQ — Accessibility Report (WCAG 2.2 AA Practices)

- **Keyboard Navigation**: Global `Ctrl+K` / `Cmd+K` Command Palette supports `ArrowUp`, `ArrowDown`, `Enter`, and `Escape`.
- **Semantic Dialogs & Charts**: Command Palette uses `role="dialog"` and `aria-modal="true"`; all ECharts containers expose `role="img"` and descriptive `aria-label` attributes.
- **Reduced Motion**: `AnimatedNumber` checks Framer Motion's `useReducedMotion()` and disables animation when requested by the OS.
- **Theme Contrast**: Dedicated light and dark CSS variable tokens maintain high text-to-surface contrast.
