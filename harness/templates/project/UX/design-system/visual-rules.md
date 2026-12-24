# Layer 1: Visual Rules

Part of the [{{PRODUCT}} Design System](README.md), which sets precedence and how exceptions are approved.
Replace every `<…>` with an approved value. A color that is not in the table needs user approval and a row first.

## Color Tokens

| Token | Light Hex | Dark Hex | Intended role |
|-------|-----------|----------|---------------|
| `primary` | `<hex>` | `<hex>` | Buttons, selected tab, links, brand accents |
| `onPrimary` | `<hex>` | `<hex>` | Content over `primary` |
| `background` | `<hex>` | `<hex>` | Screen backgrounds |
| `surface` | `<hex>` | `<hex>` | Cards, dialogs, bottom sheets |
| `textPrimary` | `<hex>` | `<hex>` | Titles and body text |
| `textSecondary` | `<hex>` | `<hex>` | Metadata, placeholders, supporting labels |
| `error` | `<hex>` | `<hex>` | Errors and destructive actions |

## Typography

| Role | Size / line height | Weight | Use |
|------|--------------------|--------|-----|
| `<role>` | `<size>` | `<weight>` | `<use>` |

## Spacing, Shape And Touch

- Spacing scale: `<values>`. Corner radii: `<values>`.
- Touch targets are at least 48 dp on Android and 44 pt on iOS.

## Accessibility

- Text contrast is at least 4.5:1, or 3:1 for large text and UI components.
- Text scales with the system font size without clipping.
