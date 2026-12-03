---
name: chart
description: Shorthand rules for clear, honest data visualization (plots, charts, dashboards, engineering figures). Use before writing any plotting code (matplotlib, plotly, Vega, D3, Recharts) or producing a figure for a PR, report, paper or slide.
---

# Data visualization

## Choose the form from the question

- Change over time → line. Compare categories → horizontal bar, sorted.
- Distribution → histogram, ECDF, or box/violin. Relationship → scatter.
- Part of whole with ≤4 parts → stacked bar. Never pie for more than 3.
- Error or tolerance → line with shaded band; state what the band is (1σ, 95%).
- Many series → small multiples sharing axes, not a spaghetti plot.

## Make it readable

- Title states the finding ("Euler drifts 4% per orbit; RK4 stays under 0.01%"),
  not the axes. Subtitle gives data source and conditions.
- Axes labeled with quantity and unit: `Altitude [km]`. SI units by default.
- Label lines directly at their ends instead of legends where possible.
- Bars start at zero. Use log scales when data spans orders of magnitude, and
  say so on the axis.
- Gridlines light or absent. No 3D, shadows, gradients or chart junk.

## Color

- One accent for the point of the chart; everything else neutral gray.
- Categorical: up to ~6 distinguishable hues (Okabe-Ito is colorblind-safe).
  Sequential: one hue light→dark (viridis). Diverging: two hues around a
  meaningful zero.
- Never rely on color alone: also vary marker, dash or direct label.
- Same series = same color across every figure in a document.

## Reproducibility

- Plots come from a script checked into the repo, reading versioned data, run
  inside the pinned environment. Save vector (SVG/PDF) plus a PNG at 2x.
- Matplotlib: set rcParams once (font size ≥ 10 pt, `constrained_layout`,
  `savefig.bbox="tight"`) in a shared style file, not per plot.
- Use tabular figures for numbers in tables and annotations.

## Check

Render and look at it. Ask: what is the one takeaway, and does a viewer get it
in five seconds?
