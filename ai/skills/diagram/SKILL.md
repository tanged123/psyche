---
name: diagram
description: Draw code, architecture, data-flow, state and math diagrams as local, editable files (Excalidraw with LaTeX, or Mermaid). Use when asked for a diagram, architecture sketch, flowchart, state chart, or an explanation that needs equations next to boxes and arrows.
---

# Diagrams

Diagrams stay local and editable. Never upload to excalidraw.com or share links.

## Pick the format

| Need | Format | Where |
| --- | --- | --- |
| State machine, sequence, simple flow in a PR or README | Mermaid fenced block | inline in `.md` |
| Architecture or code map for hand editing | Excalidraw | `docs/diagrams/<name>.excalidraw` in repos |
| Anything with equations, or a note in the vault | Obsidian Excalidraw | `<vault>/<area>/<name>.excalidraw.md` |

## Content rules

- Draw the real mechanism: actual module, type and function names, real data
  shapes, arrows labeled with what flows (type, message, unit, rate).
- One question per diagram. Title states it. Under ~15 nodes; split otherwise.
- Group by ownership or process/thread boundary, matching directory structure.
- Mark external systems, persistence and trust boundaries distinctly.
- Equations: SI units, define every symbol once, frames stated (e.g. `^N` NED,
  `^B` body).

## Excalidraw mechanics

- Plain `.excalidraw` is JSON `{"type":"excalidraw","version":2,"elements":[...],
  "appState":{...},"files":{}}`. Give every element a stable `id`, integer
  `x/y/width/height` on a 20 px grid, `roughness: 0`, `fontFamily: 3`
  (monospace) for code names. Bind arrows with `startBinding`/`endBinding` and
  list them in each shape's `boundElements`.
- Obsidian Excalidraw (`.excalidraw.md`) embeds the same scene. For LaTeX, add an
  `image` element whose `fileId` maps in the `## Embedded Files` section to
  `<fileId>: $$<latex>$$`; the plugin renders it with MathJax. Keep a
  `## Text Elements` section listing each text element as `<text> ^<id>`.
- Palette: dark strokes `#1e1e2e`, accents `#89b4fa` (blue), `#a6e3a1` (green),
  `#f38ba8` (red) used for meaning, not decoration. No fills beyond light tints.

## Check

Open or render it (VS Code Excalidraw extension, Obsidian, or `mmdc` for Mermaid)
and look at it before handing it over. Overlaps or unreadable labels are bugs.
