# ChurnIQ — Performance Report

## Backend Optimizations
- **Response Compression**: `GZipMiddleware(minimum_size=1024)` enabled on FastAPI.
- **Request Tracing**: `X-Request-ID` and `X-Response-Time-Ms` headers emitted on every HTTP response.
- **Database Indexing**: Composite tenant indexes `(organization_id, ...)` across customers, predictions, audit logs, security events, and digital twin events.
- **Pagination & Limits**: Server-side pagination on `/customers` and bounded query limits on analytics/monitoring endpoints.

## Frontend Optimizations
- **TanStack Query Caching**: `staleTime: 15_000` prevents redundant API calls on navigation.
- **Route Code Splitting**: Next.js 15 App Router splits all 33 routes automatically (shared First Load JS: `106 kB`).
- **Reduced Motion**: `AnimatedNumber` respects `useReducedMotion()`.
