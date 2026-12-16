# Icon system

Spec for the icons on the book landing page and the audio companion site.
Governing design system: [NDS](https://www.design.gov.ng) (icons: Phosphor 2.1.1, Fill weight).
Process spec: `icon-system` skill (Owl-Listener/designer-skills).

## Grid

- Art grid: **24 × 24** design units (Phosphor draws on 256 and is normalised to 24 at render; keep the source `viewBox` untouched).
- Padding: 2 units on each side, so artwork lives inside a 20 × 20 live area.
- Keylines: square 20 × 20, circle ⌀20, vertical rectangle 16 × 20, horizontal rectangle 20 × 16.
- Optical overflow (e.g. the corner of `arrow-square-out`) may pass the keyline by up to 1 unit; never clip.

## Stroke, corner, fill

- **Fill only.** NDS defaults to the Fill weight; there is no stroke-style icon on these products and no mixing of weights within a view.
- Corner radius follows the Phosphor source geometry. Do not round, sharpen or hand-edit paths.
- Optical corrections (alignment, weight balance) are fixed at the source. Never scale a path non-uniformly.

## Sizes

| Token | Size | Use |
|---|---|---|
| `--nds-size-icon-sm` | 16 px | inline with 14 px text |
| `--nds-size-icon-md` | 20 px | default: with 16 px text, buttons, nav |
| large | 24 px | standalone navigation controls |
| feature | 32–48 px | empty states and feature blocks only, never in controls |

Never render below 16 px. Touch targets are at least 44 × 44 px even when the glyph is 20 px.

## Naming

Source file: `icon-[category]-[name]-[variant].svg`

- `category`: `action`, `navigation`, `status`, `communication`, `social`, `content`, `media`
- `name`: kebab case, the thing it depicts (`arrow-right`, `map-pin`)
- `variant`: `fill` (only weight in use)

In markup the sprite id is the NDS name: `#nds-icon-[name]` (aliases kept for NDS compatibility, e.g. `nds-icon-menu`).

## Delivery

- **SVG source**: `site/book/assets/icons/src/` (one file per icon, canonical name).
- **Sprite**: `sprite.svg`, built by `build_icons.py` at the project root. One `<symbol>` per icon, `viewBox="0 0 256 256"`, no inline styles, inherits `currentColor`.
- **Component**: the `<Icon>` pattern below, always via `<use>`, never inline paths in pages.
- Do not use emoji, image icons, or font glyphs as icons.

```html
<!-- decorative: the adjacent text already says it -->
<svg class="nds-icon" width="20" height="20" aria-hidden="true" focusable="false">
  <use href="#nds-icon-arrow-right"></use>
</svg>

<!-- standalone action: needs an accessible name -->
<button class="nds-button nds-button--tertiary nds-button--icon-only" type="button" aria-label="Close menu">
  <svg width="20" height="20" aria-hidden="true" focusable="false">
    <use href="#nds-icon-close"></use>
  </svg>
</button>
```

## Decorative vs labelled

| Case | Rule |
|---|---|
| Icon next to visible text | `aria-hidden="true"`, `focusable="false"`. The text is the name. |
| Icon inside a labelled button/link | Same: hide the icon, label the control. |
| Icon-only control | Give the control `aria-label` or a visually hidden `<span>`. Never rely on the glyph. |
| Status | Icon **plus** words, never colour alone. |

**Visible text is necessary** when the icon could mean more than one thing (`arrow-right` vs `external-link`), when an action has consequences (buy, delete, close an editor), and for every primary conversion action. Only these may stand alone, per NDS: search, menu, close, phone.

## Audit of this project's navigation

| Where | Icon | Label | Verdict |
|---|---|---|---|
| Header (mobile) | menu / close | "Menu" / "Close" visible text | labelled |
| Header buy link | arrow-right | "Buy the ebook" | decorative |
| Outbound shop links | external-link | "Selar" / "Amazon" | decorative |
| Letter pages | arrow-left | "All letters" | decorative |
| Audio buttons | play | "Play the sound" | decorative |
| FAQ accordion | plus / minus | none - state in `aria-expanded` | decorative |
| Footer social | brand logos | visually hidden names | labelled |
