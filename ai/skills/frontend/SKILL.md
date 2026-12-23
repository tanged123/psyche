---
name: frontend
description: Rules for user interfaces and websites (web apps, desktop/Electron, dashboards, landing pages, tool UIs). Use when designing, mocking up, building, styling, reviewing or verifying UI components, pages, layouts, client state or accessibility.
---

# Frontend and UI

## Design

- Follow the product's design source and existing components first.
- Restrained, functional layouts: clear hierarchy, compact spacing, readable
  type, consistent alignment on a grid.
- Flat surfaces, subtle borders, purposeful color. No decorative gradients,
  glows, heavy rounding or generic dashboard-card clutter.
- Tabular numerals for comparable numbers. No implementation jargon in product
  copy. Make the primary action obvious.

## Design in Paper

Think through frontend design on the [Paper](https://paper.design) canvas, from
the first layout idea to the final mockup, through its `paper` MCP server.
Don't use Claude Design or a mockup artifact.

1. For a new screen or a visual redesign, read the repo's tokens, fonts and
   components, then draw artboards from them with real content, at desktop and
   mobile widths.
2. Screenshot each artboard, fix what looks wrong, and show the user. Build
   after they pick a direction. Small edits to an existing screen skip Paper.
3. Build with the repo's components and tokens, reading structure and styles
   from the artboard. Paper's JSX is reference, not code to paste.
4. Screenshot the running UI at the artboard's size and compare. The repo is
   the source of truth once it ships.

Open the project's Paper file, or create one. If Paper isn't running or signed
in, ask the user to open Paper Desktop. If the `paper` tools are missing, open
Desktop once, run psyche's `scripts/mcp.py` and start a new session. Don't
switch tools.

## Accessibility (not optional)

- Keyboard access for everything, visible focus, logical tab order.
- Readable contrast (WCAG AA), semantic HTML before ARIA, labels on inputs.
- Never encode status or identity through color alone.
- Respect reduced motion and user font sizes.

## State and architecture

- Explicit loading, empty, error and partial states for every async view.
- Derive state instead of syncing copies. One owner per piece of state; server
  data through one cache/query layer, not ad hoc fetches in components.
- Ban primitives that need nuance in product code (e.g. React `useEffect` for
  data flow, raw timers, direct DOM mutation); allow them only inside a blessed
  wrapper. Enforce with lint rules (`ratchet`).
- Keep heavy computation and parsing off the render path (memoize, workers,
  or the server). Keep main-process/server code out of client bundles via
  directory boundaries and import lint rules.
- Stable interactions: no layout shift, no stale responses overwriting newer
  ones, cancel work on unmount or navigation.

## Websites

- Fast by default: server-render or static-generate content, ship minimal JS,
  optimized images with dimensions, fonts without layout shift.
- Semantic structure, real links, meaningful titles and meta, working without
  JS where content allows.

## Verify

Drive the real UI (Playwright or Chrome DevTools Protocol), not just unit
tests. Capture screenshots or video of the changed flow at desktop and mobile
widths, check keyboard-only use, and run an accessibility scan (axe). Keep a
feature map so flows have shared names. See `verify`.
