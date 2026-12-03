---
name: slides
description: Shorthand rules for building technical presentations and decks. Use when asked for slides, a deck, a talk, a design review presentation or a briefing.
---

# Presentations

## Story first

1. Write the one-sentence message of the talk and the decision or action you
   want from the audience.
2. Outline as slide titles only. Each title is a full-sentence claim
   ("RK4 cuts drift 400x at 2x cost"), not a topic ("Integrator results").
   Reading only the titles should tell the whole story.
3. Order: context → problem → approach → evidence → decision/ask → next steps.
   Put the ask on slide 2 for decision meetings.

## Slide rules

- One idea per slide. Body supports the title with one figure, diagram or at
  most ~3 short bullets.
- Figures follow the `chart` skill; diagrams follow the `diagram` skill.
- Equations: show only what the audience needs, define symbols on the slide.
- Large type (≥ 24 pt body), high contrast, generous margins, consistent grid.
- No decorative imagery, animations or templates with heavy chrome.
- Numbers carry units and uncertainty. Cite data sources in small text.
- Backup slides hold detail; the main deck stays under ~1 slide per 2 minutes.

## Tooling

Prefer text-based, version-controlled sources: Marp or Slidev (Markdown), or
LaTeX Beamer for math-heavy talks, built inside the repo's Nix shell. Use
PowerPoint/Google Slides only when the audience requires it. Export to PDF and
look at every slide before handing it over.

## Speaker notes

Write notes as what you will say, including the transition into the next
slide. Note the expected questions and the backup slide that answers each.
