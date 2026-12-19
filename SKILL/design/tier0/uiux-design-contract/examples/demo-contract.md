# CareLoop — UI Design Contract

- Brief: healthcare booking for seniors, calm and trustworthy
- Catalog snapshot: UI UX Pro Max 2.15.0 @ `4c3e245ba35b` (2026-12-16), MIT; catalog sha256 `73067d76e546278b...`
- Stack: react
- Enforce with: `python scripts/audit.py <project-dir> --contract <contract.json> --strict`

## 1. Product profile

**Healthcare App** (catalog row 8, match: explicit, score 100)

- Key considerations: Accessibility mandatory. Calming aesthetic.
- Palette focus: Calm blue + health green + trust
- RTL level: partial

## 2. Visual direction

**Neumorphism** (General, status: active) — `styles.csv#2`

- Keywords: Soft UI, embossed, debossed, convex, concave, light source, subtle depth, rounded (12-16px), monochromatic
- Effects: Soft box-shadow (multiple: -5px -5px 15px, 5px 5px 15px), smooth press (150ms), inner subtle shadow
- Best for: Health/wellness apps, meditation platforms, fitness trackers, minimal interaction UIs
- Do not use for: Complex apps, critical accessibility, data-heavy dashboards, high-contrast required
- Accessibility: risk:high|requires:contrast-text-4.5,keyboard,visible-focus,reduced-motion
- Performance: cost:low|drivers:none
- Mode support: light=supported, dark=conditional
- Recommended style chain: Neumorphism + Accessible & Ethical
- Secondary directions: Soft UI Evolution, Claymorphism

## 3. Palette (contrast-gated)

| Token | Value | | Token | Value |
|---|---|---|---|---|
| `primary` | `#0891B2` | | `on_primary` | `#000000` |
| `secondary` | `#22D3EE` | | `on_secondary` | `#0F172A` |
| `accent` | `#059669` | | `on_accent` | `#000000` |
| `background` | `#ECFEFF` | | `foreground` | `#164E63` |
| `card` | `#FFFFFF` | | `card_foreground` | `#164E63` |
| `muted` | `#E8F1F6` | | `muted_foreground` | `#475569` |
| `border` | `#A5F3FC` | | `destructive` | `#DC2626` |
| `ring` | `#0891B2` | | `on_destructive` | `#FFFFFF` |

| Text/background pair | Ratio | Required | Pass |
|---|---|---|---|
| primary/on_primary | 5.70 | 4.5 | yes |
| secondary/on_secondary | 9.88 | 4.5 | yes |
| accent/on_accent | 5.57 | 4.5 | yes |
| background/foreground | 8.76 | 4.5 | yes |
| card/card_foreground | 9.11 | 4.5 | yes |
| muted/muted_foreground | 6.62 | 4.5 | yes |
| destructive/on_destructive | 4.83 | 4.5 | yes |

Palette notes: Calm cyan + health green

## 4. Typography

**Medical Clean** — Sans + Sans · heading: **Figtree** · body: **Noto Sans** (`typography.csv#30`, scored)

```css
@import url('https://fonts.googleapis.com/css2?family=Figtree:wght@300;400;500;600;700&family=Noto+Sans:wght@300;400;500;700&display=swap');
```

## 5. Landing / flow pattern

**Hero + Testimonials + CTA** (token-match) — `landing.csv#2`

- Requested by product row: Social Proof-Focused
- Section order: Hero > Problem statement > Solution overview > Testimonials carousel > CTA
- Primary CTA placement: Hero (sticky) + Post-testimonials
- Color strategy: Hero: Brand color. Testimonials: Light bg #F5F5F5. Quotes: Italic, muted color #666. CTA: Vibrant

## 6. Data & motion

- Chart: **Line Chart** for *Trend Over Time* (`charts.csv#1`) — use when: Data has a time axis; user needs to observe rise/fall trends or rate of change over a continuous period; avoid when: Fewer than 4 data points (use stat card); more than 6 series (visual noise); no time dimension exists; a11y fallback: Visible data table plus concise trend summary. Keyboard: focus reveals hover values; +/- buttons zoom; Reset restores the full range.
- Motion: **Hover Micro-interaction / Subtle** (intensity 3, `motion.csv#1`) — trigger: hover; duration: 150-200ms; easing: power1.out
  - Avoid: Don't animate layout-affecting props (width/height/margin) on hover

## 7. Top UX guardrails (catalog-grounded)

- **Color Contrast** (Accessibility, High) — Do: Minimum 4.5:1 ratio for normal text; Avoid: Low contrast text (`ux-guidelines.csv#36`)
- **Color Only** (Accessibility, High) — Do: Use icons/text in addition to color; Avoid: Red/green only for error/success (`ux-guidelines.csv#37`)
- **Alt Text** (Accessibility, High) — Do: Descriptive alt text for meaningful images; Avoid: Empty or missing alt attributes (`ux-guidelines.csv#38`)
- **Heading Hierarchy** (Accessibility, Medium) — Do: Use sequential heading levels h1-h6; Avoid: Skip heading levels or misuse for styling (`ux-guidelines.csv#39`)
- **ARIA Labels** (Accessibility, High) — Do: Add aria-label for icon-only buttons; Avoid: Icon buttons without labels (`ux-guidelines.csv#40`)

## 8. Stack guidance — `react`

- **Use semantic HTML** (Accessibility) — Use semantic HTML elements for their intended behavior. (`stacks/react.csv#43`)
- **Manage focus properly** (Accessibility) — Handle focus for modals dialogs (`stacks/react.csv#44`)
- **Announce dynamic content** (Accessibility) — Use ARIA live regions for updates (`stacks/react.csv#45`)
- **Label form controls** (Accessibility) — Associate labels with inputs (`stacks/react.csv#46`)
- **Use context for global data** (Context) — Context for theme auth locale (`stacks/react.csv#32`)

## 9. Anti-patterns to avoid

- Bright neon colors
- Motion-heavy animations
- AI purple/pink gradients
- Style boundary: Complex apps, critical accessibility, data-heavy dashboards, high-contrast required

## Warnings

- `style-boundary-conflict:accessibility`

---
Static contract only: visual quality, real screen-reader behavior, and responsive layout still require browser/manual verification.
