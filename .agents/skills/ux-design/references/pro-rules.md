# Pre-Delivery UX Polish Checklist — Mobile App Interface (Android & iOS)

Load this checklist during final visual inspection or UX polish pass of either app's UI. Platform
mechanisms are given as *(Android: …; iOS: …)*.

---

## Icons & Visual Assets

| Rule | Standard | Avoid | Why It Matters |
|------|----------|-------|----------------|
| **Vector Icons Only** | Vector icons *(Android: Material Symbols / `ImageVector`; iOS: SF Symbols / PDF/SVG assets)*. | Emojis (🎨 ⚙️ 🚀) or raster PNG icons for system controls. | Vector icons scale crisp on high-DPI displays, adapt to dark mode, and match theme tokens. |
| **Consistent Stroke/Style** | Use unified icon weight/fill style across toolbars (e.g. outlined by default, filled when selected). | Mixing filled and outline icons randomly within the same toolbar. | Maintains cohesive visual language. |
| **Touch Target Margin** | Expand touch bounds to the platform minimum *(Android: 48×48dp; iOS: 44×44pt)*. | Tiny 24×24 tap targets with no padding around them. | Prevents missed taps and user frustration on mobile screens. |
| **Icon Alignment** | Vertically align icons to the text baseline with a consistent 8pt/dp gap. | Off-center icons or misaligned text-icon pairings. | Prevents subtle visual imbalance. |

---

## Interactive Controls & Touch Feedback

| Rule | Do | Don't |
|------|----|-------|
| **Tap Feedback** | Provide immediate visual press response (ripple / highlight / opacity change) within 100ms. | Static buttons that show no response when pressed. |
| **Disabled State Clarity** | Reduce opacity (e.g. 0.38) and actually disable the control. | Tappable-looking controls that silently ignore user touches. |
| **System Bar Insets** | Apply safe-area / window insets *(Android: `WindowInsets.safeDrawing`; iOS: safe-area layout)*. | UI controls clipped behind status bar, camera notch/Dynamic Island, or gesture bar. |
| **Slider Affordance** | Show the active value while dragging range/numerical sliders (font size, margin, intensity). | Invisible value sliders where users must guess current level. |
| **Dialog Confirmation** | Prompt user before discarding unsaved note edits or deleting items. | Abrupt screen dismissal with accidental data loss. |

---

## Screen States & Polish

| State | Checklist Item |
|-------|----------------|
| **Loading** | Skeleton/shimmer or centered progress indicator; non-blocking elements disabled. |
| **Content** | Primary document/note content dominates view; controls anchored in ergonomic reach zone. |
| **Empty** | Helpful illustration/icon + clear prompt copy + CTA button (e.g., "Create a New Note"). |
| **Error** | Human-readable message + Retry CTA button + WARN/ERROR log captured. |
