# Anti-Slop Design Plan — CareLoop

> Brief: clinic appointment booking for seniors, calm and trustworthy
>
> Snapshot: https://github.com/Nutlope/hallmark @ 04977e15f3df (2026-12-16, MIT) · tool 1.0.0

## 1. The job

**book** — book (a restaurant, a class, a clinic, a studio) (inferred: no)

| Field | What the page does |
|---|---|
| Action | a booking picker (party, date, time) opened from the nav and the hero, or the next free times as buttons; repeated beside the menu or the classes, never only at the foot. |
| Sections | the room or the food as a photograph with little or no head; the menu (a Switcher by lunch and dinner, or rows with prices); for classes the timetable as a Schedule; how to find it; hours and address as a section of their own. |
| Ends | hours, address and the booking again. A fine room may have almost nothing: one photograph, the menu, the booking. |

Source: anatomy.md#book

## 2. Ask once (four questions)

| Question | Answer on record | Rule |
|---|---|---|
| What real material can you supply: photos, product screenshots, real numbers, logos, copy? | — ask | Nothing is invented. Missing content is built as a sample slot and marked in the handoff. |
| Who reads this page, and what do they already know? | older adults and caregivers | Audience shapes register and specificity, not decoration. |
| What must the visitor do, and is this job (book) the right one? | job:book | The page is built around the job and ends on it. |
| Any tone words or references the page must follow? | calm, plain-spoken | If none are given, the selected theme's material or the custom direction sets the register. |

## 3. Pre-flight

- **read-project-design** — Read design.md / DESIGN.md / .hallmark/brand-spec.md if present; inherit locked decisions.
- **inventory-project** — Inventory the framework, fonts, palette tokens and existing components before adding any new token.
- **real-material** — Capture the product from a URL or dev server when available; use real supplied numbers, not demo metrics.
- **photo-policy** — The upstream library lists 755 openly licensed photos (Wikimedia Commons). Credit each used photo with author, licence and page link; no photo binaries ship with this skill.
- **missing-facts** — If content is missing, build a visible sample slot marked in the handoff; never state a price, date, person, count, review or client as fact.
- **repeat-memory** — If the project already has earlier builds or review notes, choose a different composition or note the delta in the stamp; this package does not read or write .hallmark/log.json.

## 4. Direction

Mode: **selected** · match mode: **matched** · seed: 0

### Candidates (3)

| # | Theme | Genre | Posture | Display | Paper | Accent | Score | Material |
|---|---|---|---|---|---|---|---|---|
| 1 | Dose (dose) | modern-minimal | committed | Schibsted Grotesk (grotesk-sans) | light / L97.6 / hue 88 | chromatic-green / hue 160 | 2 | warm morning paper with a fibre grain and window light, translucent tinted plastic, green-black ink, Schibsted Grotesk over Instrument Sans with DM Mono pharmacy labels, moulded controls, one pharmacy green |
| 2 | Ribbon (ribbon) | atmospheric | committed | Instrument Sans (grotesk-sans) | light / L98.5 / hue 85 | chromatic-teal / hue 190 | 1 | warm off-white or blue-black night, Instrument Sans at a quiet weight over Figtree, machined parts lit from above, the hour drawn as light on a generated canvas, one signal |
| 3 | Midnight (midnight) | atmospheric | committed | Mona Sans (grotesk-sans) | dark / L14 / hue 264 | cool / hue 230 | 1 | midnight-blue ground to every edge, cool white ink, Mona Sans expanded at 300 over its normal width, square-cut surfaces in lightness steps, photographs as moonlight, one azure signal |

- **dose** keywords matched: clinic, calm · ref themes/index.json#dose
- **ribbon** keywords matched: calm · ref themes/index.json#ribbon
- **midnight** keywords matched: calm · ref themes/index.json#midnight

### Selected theme: Cobalt

**Material:** cool near-white paper, blue-grey ink and hairlines, Familjen Grotesk over IBM Plex Sans, a generated ASCII field on an 8 by 16 cell, keycaps and cut-corner panels, JetBrains Mono on graphite, one electric cobalt signal

- Display: Familjen Grotesk (grotesk-sans)
- Paper: light / L98.5 / hue 250
- Accent: cool / hue 256
- Photo register: duotone graphite paper
- Pictured shapes: Feature Ledger, Field hero
- Tokens and notes source: themes/index.json#cobalt

Tokens:

```css
:root {
  --color-paper: oklch(98.6% 0.005 250); --color-paper-2: oklch(96.2% 0.008 252); --color-paper-3: oklch(93% 0.011 252);
  --color-ink: oklch(21% 0.028 262); --color-ink-2: oklch(36% 0.022 260); --color-muted: oklch(50% 0.018 258);
  --color-rule: oklch(90% 0.009 252); --color-rule-2: oklch(83% 0.012 252);
  --color-graphite: oklch(21% 0.024 262); --color-graphite-2: oklch(26.5% 0.026 262); --color-graphite-ink: oklch(93% 0.010 250); --color-graphite-muted: oklch(69% 0.022 256);
  --color-accent: oklch(52% 0.19 258); --color-accent-2: oklch(76% 0.13 254); --color-accent-wash: oklch(95% 0.028 256); --color-accent-ink: oklch(98.6% 0.005 250); --color-focus: oklch(52% 0.19 258);
  --color-accent-deep: oklch(43% 0.2 262); --color-accent-edge: oklch(39% 0.16 260);
  --color-glyph-1: oklch(89% 0.025 254); --color-glyph-2: oklch(81% 0.045 255); --color-glyph-3: oklch(70% 0.085 256); --color-glyph-4: oklch(60% 0.13 257);
  --color-graphite-glyph-1: oklch(33% 0.03 262); --color-graphite-glyph-2: oklch(41% 0.05 260); --color-graphite-glyph-3: oklch(53% 0.1 258);
  --color-key-face: oklch(99.4% 0.003 250); --color-key-edge: oklch(80% 0.016 254);
  --font-display: "Familjen Grotesk", system-ui, sans-serif; --font-body: "IBM Plex Sans", system-ui, sans-serif;
  --font-outlier: "JetBrains Mono", ui-monospace, monospace;
  --radius-card: 8px; --radius-input: 6px; --radius-pill: 999px;
  --cell-w: 8px; --cell-h: 16px; --cut: 8px; --cut-l: 16px;
  --rule-hair: 1px; --shadow-card: 0 1px 2px oklch(21% 0.028 262 / 0.06);
  --shadow-key: 0 3px 0 0 var(--color-key-edge), 0 6px 8px -4px oklch(21% 0.028 262 / 0.28), inset 0 1px 0 oklch(100% 0 0 / 0.9);
  --shadow-key-accent: 0 3px 0 0 var(--color-accent-edge), 0 6px 8px -4px oklch(30% 0.12 260 / 0.45), inset 0 1px 0 oklch(100% 0 0 / 0.22);
  --shadow-key-press: inset 0 1px 2px oklch(21% 0.028 262 / 0.14);
  --tracking-display: -0.028em; --display-weight: 600;
}
```

Do-nots:

- Never a warm accent, a pill or a gradient button.
- Never noise for its own sake: the field maps traffic or state the product has, and no type sits on its densest cells.
- Never fake code: a snippet compiles or returns; with no host in the prompt, call `example.com`.

Build hint:

```html
<link href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@500;600&family=IBM+Plex+Sans:wght@400;500&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
```

```css
h1, h2, h3 { font-family: var(--font-display); font-weight: 600; letter-spacing: var(--tracking-display); color: var(--color-ink); } h3 { font-weight: 500; }
.key { border: var(--rule-hair) solid var(--color-rule-2); border-radius: var(--radius-input); padding: 0 var(--space-lg); min-height: 48px; background: var(--color-key-face); color: var(--color-ink); font: 500 var(--text-md)/1 var(--font-display); box-shadow: var(--shadow-key); transition: transform var(--dur-micro) var(--ease-out), box-shadow var(--dur-micro) var(--ease-out); }
.key:hover { transform: translateY(-1px); } .key:active { transform: translateY(3px); box-shadow: var(--shadow-key-press); }
.key--primary { background: var(--color-accent); border-color: var(--color-accent-edge); color: var(--color-accent-ink); box-shadow: var(--shadow-key-accent); }
.cut { border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); background: var(--color-paper); }
@supports (corner-shape: bevel) { .cut { border-radius: var(--cut-l) 4px var(--cut-l) 4px; corner-shape: bevel round bevel round; } }
.graphite { background: var(--color-graphite); color: var(--color-graphite-ink); } .graphite .token { color: var(--color-accent-2); }
a { text-decoration-color: var(--color-rule-2); text-underline-offset: 0.2em; } a:hover { text-decoration-color: var(--color-accent); }
```

## 5. Shape reference (write first, name after)

| # | Macrostructure | What it is for |
|---|---|---|
| 01 | 01 · Bento Grid | Modular blocks of varying sizes laid out as an irregular grid. Each block is a feature, a figure the user gave, an image or a supplied quote. Rhythm comes from size variation, not card uniformity. Reach for it when the prompt is "many small things to show": a |
| 02 | 02 · Long Document | Reads like a memo, a letter or a journal entry. No marketing structure. Continuous prose with inline section heads. The page is literature about the product. Reach for it for case studies, founder posts, mission pages, products whose sale is philosophical. The |
| 03 | 03 · Marquee Hero | The hero is the page above the fold. A single statement or visual fills the viewport. Below the fold the page becomes something else (a list, a grid, prose). Reach for it when the brand or the person is the message: designer and director portfolios, indie prod |
| 04 | 04 · Stat-Led | The hero is a figure the user gave, with the line that says what it means. Everything that follows supports or qualifies it. Data is the narrative. Reach for it when the prompt says "we have proof in numbers": enterprise and B2B, fundraising, climate and impac |
| 05 | 05 · Workbench | Real product captures are the primary content. The page is a guided tour of the app in use, with short captions in place of marketing copy. Reach for it for SaaS, developer tools, editor extensions, anywhere seeing the product in use is the sale. Avoid when th |
| 06 | 06 · Conversational FAQ | Bold questions, prompt answers. The page reads like an honest interview with the product. Each pair may be a disclosure. Reach for it near pricing, for products that meet scepticism, for regulated or educational fields. As the primary page it opens with a hero |
| 07 | 07 · Manifesto | Polemical large type. The page tells the reader what to believe before it tells them what to buy. Often a poster's posture. Reach for it for repositioning announcements, mission-led indie products, a studio's beliefs page. Avoid for checkout, pricing or a prod |
| 08 | 08 · Photographic | Huge photographs lead the page. Text is small annotation, not headline. The design says look before it says read. Reach for it for fashion, hospitality, photography portfolios, lifestyle commerce, any brand whose product is a feeling. Avoid when the subject ha |
| 09 | 09 · Quote-Led | The hero is a quote the user supplied, with its attribution. The headline is someone else's voice. Reach for it for B2B products with strong customer voices, agency case-study pages, fundraising sites, anywhere "people like me use this" is the unlock. Avoid wh |
| 10 | 10 · Specimen | Large serif display, asymmetric column spans, hairline rules, a typographic CTA, generous whitespace. The voice of a foundry, a journal or a press. Reach for it when the prompt is about type, publishing or writing (a foundry, a journal, a press, a specimen she |
| 11 | 11 · Catalogue | Uniform grid of variations of the same thing: typefaces, palettes, SKUs. The page is a visual index of inventory. Reach for it for foundries, palette tools, font shops, colour systems, capsule collections. Avoid for narrative brands. Catalogue treats every ite |
| 12 | 12 · Letter | First-person, written, intimate. Opens with a greeting. Reads as a personal note from the founder. Reach for it for personal brands, indie founder announcements, sabbatical or pivot pages, donation appeals. Avoid for transactional commerce. Letter is intimate; |
| 13 | 13 · Index-First | The page is a list of links. No hero image, no narrative flow. Navigation as design. Reach for it for documentation hubs, knowledge bases, archive front pages, design-system entries, link pages with substance. Avoid for a hard sell (a launch, a checkout). Inde |
| 14 | 14 · Narrative Workflow | Numbered stages tell the story of how the user uses the product over time. Each section is a phase; the page is a process timeline. Reach for it for products with explicit workflows: project management, design-to-dev pipelines, writing tools. Avoid for tools t |
| 15 | 15 · Split Studio | Diptych. Every major block divides the screen, text on one side, proof on the other, and the proof keeps its side down the page (one mirror at most, never a zigzag, `layout.md` § 7). Reach for it for SaaS feature pages, developer tools that pair explanation wi |
| 16 | 16 · Feature Stack | Sticky left pane holding the heading, scroll-synced right pane cycling through related captures. Paced like film. Reach for it for premium products, complex feature stories, anywhere the pacing should be controlled as the visitor scrolls. Avoid for mobile-firs |
| 17 | 17 · Type Specimen | The typeface is the design. Foundry pages and design systems where a custom face is the proof. Reach for it for type foundries, design systems where a custom face is the differentiator, font product pages. Avoid when the brand uses an off-the-shelf face. Type |
| 18 | 18 · Portfolio Grid | Filterable cards of projects. Studio and designer homepages where the work is the product. Reach for it for design studios, agencies, photographer portfolios, any creative business where the work is the pitch. Avoid for products. Portfolio Grid is a service-bu |
| 19 | 19 · Map / Diagram | A single large spatial diagram organises the page: flowchart, floor plan, network graph, system map. Information is laid out spatially, not linearly. Reach for it for system overviews, ecosystem maps, process diagrams, organisation charts. Avoid as a substitut |
| 20 | 20 · Ecosystem Index | Multiple discovery surfaces: featured, latest, by category, by people. The platform's value is browsing, not declaration. Reach for it for community platforms, content marketplaces, asset stores, any curated catalogue front page. Avoid for single-product pages |
| 21 | 21 · Component Playground | Interactive code-and-preview blocks are the page's primary content. Each block previews a thing and shows how to copy it. Reach for it for design systems, component libraries, snippet sites, framework documentation. Avoid for marketing pages. Playground is uti |

## 6. Gates

### Floor (never waive) — 39

| ID | Section | Tell | Fix |
|---|---|---|---|
| 2a | Colour and surface | Purple-to-blue, purple-to-pink or cyan-on-dark gradient anywhere, `background-clip: text` included | one anchor hue, solid ink |
| 7a | Colour and surface | `#000`, `#fff`, `oklch(0% …)` or `oklch(100% …)` as a colour outside the token block | tint toward the anchor hue, chroma 0.005 or more |
| 38i | Type | One italic word inside an otherwise roman heading | a line break, or the whole head set one way |
| 55a | Type | An uppercase display head that can wrap with `line-height` under 1.0 | 1.0 at least, 1.02 to 1.08 recommended |
| 67 | Type | The tracked-caps label: a label, caption, table head, nav link, tag, chip or any text at 15px or under set uppercase or in small caps, or letter-spaced past 0.03em. House rule. Legal: a wordmark; a control on a page whose display is itself uppercase, tracked 0.04em or less | the body face, a step smaller, sentence case, untracked |
| 4 | Structure and layout | A card inside a card | one containment layer |
| 6a | Structure and layout | A hero sized in `vh` | `dvh` or `svh` |
| 24a | Structure and layout | A raw `padding`, `margin` or `gap` length where a `--space-*` token exists | the token |
| 34 | Structure and layout | Horizontal scroll at any width 320 to 1920; `overflow-x` missing on `html` and `body`; `100vw` widths | `overflow-x: clip` on both, `width: 100%` |
| 44b | Structure and layout | Headline, lede, primary action and the visual's focal point not all visible at 1280 x 800 without scrolling | pull the display clamp down, tighten leading, a two-line lede, trim padding |
| 44d | Structure and layout | At 1920 x 1080 the container has no `max-width`, gutters under 120px, a grid gains columns, or the hero no longer fits | cap 1360 to 1520 and centre; hold column counts; cap `vw` visuals |
| 50 | Structure and layout | An image-bearing grid track on bare `1fr`; a display head without `overflow-wrap: break-word; min-width: 0` | `minmax(0, 1fr)`; `break-word`, never `anywhere` |
| 53 | Structure and layout | CSS-only radio tabs at `position: absolute; top: 0` with no JS guard (the page jumps on every click) | radios in flow at zero size, or a handler with `preventScroll` |
| 56 | Structure and layout | Two `position: sticky; top: 0` elements (a section head sliding under the nav) | `top: var(--banner-height)` on the second; `--z-sticky-nav` above `--z-sticky` |
| 58 | Structure and layout | More than about 80 words in any 900px window at 1440, or a hero with more than two text blocks before its actions. House rule | headline, one sentence, actions; a section is a head block, then its composition (`layout.md` § 4) |
| 19 | Chrome and copy | Copy tells: placeholder names (Jane Doe), startup clichés (Acme, Nexus), buzzwords (seamless, robust, empower, supercharge, elevate, effortless, unlock, unleash, next-generation, world-class, best-in-class, industry-leading, mission-critical, future-proof), the rebuttal cadence three or more times ("Not a feature. A platform."), "quietly trusted by", em or en dashes, filler openers ("Built for the modern team", "In today's landscape"), a stock second action beside the primary (*Learn more*, *Get started*, *Book a demo*). A stock footer line (*All rights reserved*) is a `WARN`; the page's own name is never a cliché | say what the product does, in its own nouns |
| 20 | Chrome and copy | The Hallmark stamp missing from the first lines of CSS (build form or checked form) | write it |
| 46a | Chrome and copy | An invented metric, testimonial, logo wall or case-study count | the user's number, a text slot (`craft.md` § 8), or nothing |
| 47a | Chrome and copy | A hand-drawn browser bar (traffic lights, URL pill) or OS window title bar | a real screenshot in a `<figure>`, or no chrome |
| 54 | Chrome and copy | The eyebrow: short inert type before a heading that announces it, in any geometry (stacked, beside, pill, ordinal, category tag over a card, `TRUSTED BY` over logos). House rule. Legal: `<figcaption>`, `<th>`, `<label>`, a nav or tab label, a byline or `<time>`, a unit after its figure, a real filename, a live `role="status"` chip, one linked announcement going somewhere real | open the section another way (`craft.md` § Opening a section) |
| 63 | Chrome and copy | Template punctuation: meta strings joined with middle dots (`A · B · C`), an arrow glued to link or button text (`Learn more →`), decorative status dots before labels, `WORD - fragment` labels. House rule. Legal: one dot in a byline, a caption or a live state, a marquee's repeating separator. The script fires from two dots; one dot is judged | line breaks, columns, hairlines; a verb as the label |
| 70 | Chrome and copy | The fake send: a form or control that prints success ("Sent", "Reserved", "You're on the list", "Thanks") with no request behind it, or confirms something the prompt never offered | an empty `data-endpoint` and no success state until the form is wired; the handoff names the endpoint |
| 10a | Motion and interaction | `transition: all`; animating `width`, `height`, `top` or `left` | list the properties; `transform` and `opacity` |
| 15 | Motion and interaction | A focus ring that fades in | instant |
| 17 | Motion and interaction | Tooltip focus delay equal to hover delay | hover 800 to 1000ms, focus 0 |
| 18 | Motion and interaction | Auto-rotating content with no pause on hover and focus | pause on hover and focus, and a visible pause control on anything moving past 5 seconds |
| 26a | Motion and interaction | An interactive element with no `:focus-visible`, a ring under 3:1 against what it is drawn over, or an outline removed with nothing in its place | a ring at 3:1 or better, instant |
| 27 | Motion and interaction | A keyframe or transform transition without a `prefers-reduced-motion: reduce` fallback (`transition: all` over a hover transform counts) | add it |
| 28a | Motion and interaction | A video autoplaying without `muted`; `loading="lazy"` on the LCP element | `autoplay muted loop playsinline`; `fetchpriority="high"` on an LCP image, a preloaded poster for an LCP video |
| 39a | Motion and interaction | Input states that break: border width shifting between states, a focus ring built from `border`, an input taller or shorter than its adjacent button, disabled by opacity alone | constant border, `outline`, shared height, three disabled channels (opacity, `cursor: not-allowed`, the native attribute) |
| 62 | Motion and interaction | Content hidden at rest: a reveal class setting `opacity: 0` or `visibility: hidden` that depends on JavaScript to show it, with no `.js` scoping, no self-running CSS animation and no `@starting-style`, so the page ships blank when a script fails | visible by default; hide only under a `.js` class, or animate from visible with `@starting-style` |
| 30a | Assets and access | An emoji standing in for an icon | one icon library, custom SVG, or typography |
| 33 | Assets and access | A decorative `<svg>`, `<canvas>` or CSS-art element with neither `aria-hidden="true"` nor a label | hide it or name it |
| 76 | Assets and access | A broken image: an `<img>` with no source or one that does not load; a library photo with no credit on the page; a paid stock photo (a free stock hotlink is a WARN) | the real file, or a library photo credited in the footer (`imagery.md` § 2) |
| 73 | Assets and access | Text painted under another element: an opaque box, an image or another run of text covers a line of it (sticky and fixed chrome excepted) | give the text its own space, or its own surface above the cover |
| 40 | Assets and access | Text, icon, focus ring or a field's edge under its contrast threshold against its computed background (body 4.5:1 or APCA Lc 60; large text, icons, rings and field edges 3:1 or Lc 45) | fix the pair; a field edge takes `--color-muted` |
| 41 | Assets and access | Button text within 5% L and 0.05 chroma of its fill; `--color-accent-ink` missing where the accent carries text; a dark panel that does not swap its text colour; grey text on a coloured surface | the paired ink token |
| 48 | Assets and access | A colour or `font-family` literal outside the token block | lift it into the tokens |
| 49a | Assets and access | A button label or primary nav link wrapping at any width 320 to 1920 | shorten it; `white-space: nowrap` |

### Reflex (default; waive only on the record) — 50

| ID | Section | Tell | Fix |
|---|---|---|---|
| 2b | Colour and surface | Gradient text in any other hue. Guard: a single-hue ramp (stops within 40°), both stops tokens, 40 and 41 pass | solid ink; weight or a display face |
| 7b | Colour and surface | A surface token that resolves to a pure absolute. Guard: stamp says `surface: absolute`, 40 and 41 pass. mm allows `#fff` paper | tint the paper |
| 22 | Colour and surface | Zero-chroma neutrals on a page with an anchor hue. mm exempt | chroma 0.005 or more |
| 23 | Colour and surface | Accent past ~5% of any viewport without a declared posture; the render tier fails past 8% (at 30%). A declared surface colour under a stated posture is not accent | retreat, or declare the posture in the stamp |
| 29 | Colour and surface | Glow and wash: aurora or mesh blobs behind text, floating blurred orbs, a chromatic radial halo or spotlight, a coloured zero-offset glow shadow on dark. at allows two fixed radial blooms, each 20 to 30% of the canvas, never animated | a solid or grained surface; elevation by lightness, shadows with offset and blur |
| 65 | Colour and surface | The named look on a custom or unthemed build: cream paper (L 90 or over, hue 55 to 105), a high-contrast serif display and a terracotta or clay accent (hue 15 to 55). A catalog theme carrying it is dealt only on its keywords. Guard: the prompt pins it | move one axis: the accent first, the paper second, the display last |
| 74 | Colour and surface | The stock swatch: a framework's default palette (Tailwind's indigo-500, violet-600, slate-900 and kin) as a token or utility. Guard: the pre-flight found it in the project | a colour mixed for the page in OKLCH |
| 1 | Type | Inter, Roboto, Open Sans, Poppins, Lato or a system face as the display | a display face from the theme or `fonts.md` |
| 25 | Type | Running prose `max-width` outside 45 to 75ch, or rendered lines of about 88 characters or more over three lines; a lede or caption of two sentences or fewer may sit from 28ch | `max-width: 65ch` |
| 37 | Type | More than three font families. Guard: a font slot (`craft.md` § 8) with its stand-in waived on the record | display, body, one outlier |
| 38ii | Type | An italic display system. Guard: declared on `--font-display`, on every head at that level, true italic with `font-synthesis: none` | roman display |
| 38iii | Type | The accented word: one word or phrase in a heading set apart by colour, weight, a highlight or an underline. Guard: the theme names it as its signature and it appears once, in the hero | the whole head one way; a line break; a second line at a second size |
| 55b | Type | A single-line caps lockup under 1.02. Guard: it cannot wrap at 320px | leave it |
| 64 | Type | Mono as costume: monospace on labels, captions, meta rows, table heads or small type when neither display nor body is mono and the content is not code, a figure or a measurement. Guard: the theme's material is mono, or the text is code | labels in the body face, a step smaller, normal case |
| 75 | Type | Text that strains: running text under 12px, functional text under 11px, multi-line prose leaded under 1.3 | body 16px at 1.5 to 1.65; labels one step smaller |
| 3 | Structure and layout | Card tells: three equal columns of icon-above-heading tiles, an icon in a rounded tile above a heading, a thick coloured side stripe on a card | vary widths and heights, inline icons, hairline or no border |
| 6b | Structure and layout | A hero 92dvh or taller with no stamped `hero:` posture, or title, lede, action and mark all on one centred axis. Guard: 44b passes. at and pl reach the centred canvas as their normal answer | at most two centred elements; break one alignment |
| 8 | Structure and layout | The AI template (hero, three features, call to action, footer), or the same shape as one of the last three logged builds | build differently; read `.hallmark/log.json` |
| 9 | Structure and layout | Every section separated the same way with the same gap | climb different rungs of the surface ladder in different places |
| 24b | Structure and layout | Off-scale spacing. Guard: three at most, each an optical nudge | the scale |
| 44a | Structure and layout | Hero content off centre for its posture, measured on what is painted (nav to first content, against last content to the next section): Settled, Banner, Corridor and Stage want the second 1.0 to 1.5 times the first; Ledge inverts; Poster waives when anchored; a custom hero is free | centre the content in its screen (`layout.md` § 6) |
| 44c | Structure and layout | At 1440 x 900 the next section starts above y 760 or below y 900, or the hero visual's centre is more than 60px from the text block's, or it stands more than 120px from the text or is pinned to the viewport edge. Guard: a Poster, Ledge or Banner posture, a Stage visual bleeding off the outer edge (the edge clause only), or a custom run | the visual beside the text; the hero fills its screen and only its screen |
| 59 | Structure and layout | A gap under 120px between sections at 1440 (64px where the paper changes), or every gap the same. Guard: a dense macrostructure that separates with rules and colour | 120px at least, varied |
| 71 | Structure and layout | The crowded head: two or more h2 to h4 nearer what precedes them than what they head (the space above under 0.75 times the space below and 12px or more short). Heads in a box under 200px tall are exempt | at least twice the space above a head as below it |
| 72 | Structure and layout | The cramped box: text in a filled or side-bordered box over 100 x 30px closer than max(8px, 0.5em) to its sides or max(4px, 0.3em) to its top and bottom (the em part capped at 24 and 12px), or running text within 8px of a phone's edge | pad the box; a 16px gutter |
| 77 | Structure and layout | The thin section: below the hero, a body spanning under three quarters of the container at 1440 that is not a statement, or a section with no mass (no visual 300px tall, no set of three across, no list or table of three rows, no statement at the section size). Guard: a band of one line and an action, once a page | widen the body to ten columns, add a visual, set a statement, or merge the section (`layout.md` § 4) |
| 78 | Structure and layout | Section heads too small: the median `h2` below the hero renders under 40px at 1440. Guard: a Long Document, Letter or Photographic shape, whose heads are inline or annotation | `h2` at `--text-section`, item titles at `--text-title` (`layout.md` § 2) |
| 79 | Structure and layout | The dead band: at 1440 x 900, more than 160px of nothing between the hero's lowest content and the fold or the hero's foot, whichever comes first. Guard: a Ledge or Poster posture | centre the content and grow the visual or the head; never fill with copy |
| 80 | Structure and layout | The drawn illustration: an inline SVG or CSS figure of an object, plant, animal, person, product, building, landscape or scene past icon size (the render tier flags an SVG of 120px or more with three curves or three fills and no text). Guard: a chart, map or diagram of real data or a real system, named as one (`class` or `aria-label`), or the user's logo | a photograph from the library or the user, the product built, or type at scale (`imagery.md`) |
| 81 | Structure and layout | The empty picture: a `data-slot`, or a gradient block 300 x 200px or larger, showing nothing but its wash: no image, video or built sample | the user's image, a library photograph (`theme.mjs photos`) or the product at full fidelity (`imagery.md` § 3) |
| 82 | Structure and layout | The counting device: 24 or more identical marks (ticks, dots, bars, squares) standing for a quantity, one for each bottle, identity or day. Guard: a chart whose marks differ in value or colour | set the number in type |
| 83 | Structure and layout | The photo wall: below the hero, photographs cover more than about a third of the page at 1440 (45% on a Photographic or Portfolio Grid shape), so it reads as a stock gallery. Guard: a gallery or portfolio of the user's own work | keep the strongest pictures, set big; carry the rest in the theme's material: type, figures, the product, a table (`imagery.md` § 5) |
| 84 | Structure and layout | The fake product: the page shows a built mock of a product that exists and could be reached (a URL, a running dev server, a project in the folder, an app on the machine), or a drawn interface where a screenshot belonged. Guard: the product does not run yet, or capturing it would show private data | run it, put it in a telling state and capture it with `scripts/capture.mjs` or the OS; frame the captures in the theme (`imagery.md` § 4) |
| 85 | Structure and layout | The stock close: the last section before the footer, or the footer, is an email sign-up (a form of one or two fields, one an email) on a page whose job is not one where a mailing list is native (subscribe, join, attend, listen, visit), or whose stamp names no `job:`. Guard: the user asked for a sign-up; a form whose button books, enquires, orders or starts the product | end on what the visitor came to do, in the form the job takes (the booking, the buy box, the download, the next date and the address, the latest issue), or on the last strong section (`anatomy.md`) |
| 42 | Chrome and copy | Chrome by reflex: the AI nav (wordmark left, inline links, button right, hairline under) or the AI footer (four link columns, social row, copyright) without the stamp naming it | decide it and name it (`nav:`, `footer:`), or build another shape |
| 46b | Chrome and copy | A bare figure as the hero's only headline. Guard: user-supplied and labelled | pair it with the line that says what it means |
| 47b | Chrome and copy | A phone, laptop, terminal or editor frame. Guard: one frame, real content inside | one frame or none |
| 47c | Chrome and copy | Imitation material: a hero "product UI" of styled divs outside a `data-slot`, a many-vertex `clip-path` standing in for a photo's edge, CSS bevels or embossing faking a physical object, a decorative grid or stripe background with nothing under it. Guard: the theme's material is geometry and the drawn thing is geometry, not a picture | the product built inside a slot, a real asset, or nothing |
| 66 | Chrome and copy | Decoration text: rotated vertical text with nothing to say, scroll cues, a version badge or `BETA` pill in the hero, a weather or locale strip, a mono-caps strip under the hero, credit captions under stand-ins, a `01 / 4` count on tiles. Guard: the prompt is a launch, a venue or a distributed studio and the text is a fact | delete it; a lost fact becomes a caption or a footer line |
| 68 | Chrome and copy | The wireframe page: more than five empty `data-slot`s on one page (a slot holding an image or a built sample is not empty), or four or more in one row (a team of blank portraits, a range of blank bottles). Guard: the user asked for that many slots and named them | set the set in type (names, roles, facts in a list or table); a slot that stays holds a library photo or the product (`imagery.md` § 3) |
| 69 | Chrome and copy | The echo: one fact (a price, a time, a date, a count) printed in four or more sections (repeats inside one section count once), or a section's last line restating its heading. Guard: a ledger or table whose rows repeat a value by nature | say each fact once, where it does work |
| 10b | Motion and interaction | Transitioning `margin` or `padding`. Guard: a morph whose outer height is invariant (the scroll-morphing nav) | `transform` |
| 11 | Motion and interaction | Hover effects: the same lift or scale on every card, more than one effect on one element, an image scaling or rotating on hover, a hover state on a non-interactive element | one signal per element, on the container, not the image |
| 12 | Motion and interaction | Bounce or overshoot easing on UI state. pl with a declared spring posture may use it on the primary action and one character moment | exponential ease-out |
| 16 | Motion and interaction | A celebratory toast for an effect the user already sees | silent success |
| 26b | Motion and interaction | Missing `:active` or `:disabled`. Guard: not a form control, no `aria-disabled` anywhere | all eight states |
| 28b | Motion and interaction | Video without `poster` or a priority hint. Guard: below the fold and not the LCP | add them |
| 39b | Motion and interaction | Control height outside 44 to 52px on a marketing page. Guard: app UI at 32 to 40px with the hit-target expansion | the number |
| 30b | Assets and access | Two icon libraries on one page. Guard: the second is a brand or platform mark in two slots at most | one library |
| 49b | Assets and access | A footer link, tab or breadcrumb wrapping. Guard: a real phrase that cannot shorten, two lines at most | shorten it |

### Ledger — 32

The same section compositions in the same order as a logged build; a fingerprint sharing more than three of six axes with a logged entry → change a composition or the order; say the delta in the stamp

### Pre-emit critique (six axes)

| Axis | 3 | 5 |
|---|---|---|
| **P** Philosophy | has a tone | has an argument a reader could disagree with |
| **H** Hierarchy | needs a second look | survives the squint test |
| **E** Execution | two or three loose details | would pass the gates first time |
| **S** Specificity | fits the category | could belong to no other product |
| **R** Restraint | keeps one decoration too many | lost something you liked |
| **V** Variety | differs from the log on three of six structural axes | shares almost nothing with the last three runs |

Stamp the first non-empty line of CSS (only @charset may precede it):

```css
/* Hallmark · pre-emit critique: P# H# E# S# R# V# · weakest: <axis>, <fix taken> */
```

- Write a /* Hallmark ... */ comment as the first non-empty CSS line (only @charset may precede it); score the planned page 1 to 5 on P, H, E, S, R and V before the sweep, and revise anything under 3 first.
- Name the weakest axis and the fix taken; straight 5s name what was cut to earn them.
- Waive a Reflex gate only below the critique line, on the record; more than three waivers reads as a house style.
- Floor gates are never waived. Finish checks are answered and never block.

### Finish checks (F1–F26; report and answer, never block)

- **F1** straight quotes in prose
- **F2** `...` for an ellipsis
- **F3** no `text-wrap: balance` on display heads
- **F4** more than one filled-primary button recipe on a page (dialogs count as their own page), or two filled buttons side by side
- **F5** an icon in a coloured coin
- **F6** display-size figures without tabular numerals
- **F7** one container recipe stamped on six or more selectors, or the pill radius on five or more selectors that are not controls, tags or badges
- **F8** more than one scroll-choreography pattern
- **F9** fake-human avatar hotlinks (this half is a FAIL) or person-keyword stock URLs
- **F10** a Lottie where CSS or SVG would do
- **F11** a highlighter band at the baseline instead of behind the x-height, or an underline thicker than 2px or offset more than 0.25em
- **F12** a flex row of unequal heights without `align-items: center`
- **F13** the outlier face carrying more than one role
- **F14** a helper-text slot with no reserved `min-height: 1lh`
- **F15** page invariants broken: more than one primary button style, container width, column gap below the hero or radius per nesting level, or more centred heading groups than left-aligned ones
- **F16** browser surfaces unthemed: no `::selection`, `caret-color` or `scrollbar-color` on a page with a committed palette
- **F17** a text block squeezed into a sliver at 1440 (under about 16 characters wide over four lines or more) (render)
- **F18** a `data-slot` rendering under 40px in either dimension at 1440, or a page with slots and no `hallmarkSlots` script (render)
- **F19** more than three font weights in running use, display and body together (render)
- **F20** a grid or wrapping row leaving one item alone on its last row under a fuller row (render)
- **F21** a heading level skipped
- **F22** justified text without `hyphens: auto`
- **F23** a document without `lang`, a `<title>` or a meta description
- **F24** a hairline border under a wide soft shadow (24px or more of blur after a negative spread) on one surface
- **F25** content a phone never gets: about 40 words or more shown at 1440 and hidden at 375, navigation aside, or a table opening with two or more columns off-screen (render).
- **F26** a paragraph that leaves one word on its last line, or a head of two or three lines ending on a stub, at 375 or 1280 (balance the head, `pretty` the copy, or rewrite)

## 7. Next steps

1. Run the pre-flight checks and ask the four questions once.
2. If direction mode is shortlist_awaiting_pick, choose a candidate slug or custom, then re-run with --pick.
3. Build the hero first and make headline, lede, primary action and the visual focal point visible at 1280x800 without scrolling.
4. Write a /* Hallmark ... */ comment as the first non-empty CSS line (only @charset may precede it) and keep colors, fonts and spacing in tokens.
5. Run the static audit: python scripts/audit.py <page-dir> --strict. Fix every Floor finding; waive Reflex only on the record.
6. Run render-dependent checks (contrast, 320-1920 wrapping, 900px density, hero fold, sloplint --render) in a real browser before shipping.
7. Send the result to a fresh-context reviewer for the hero review and the finish review.

## 8. Warnings

- **pick-outside-shortlist** — picked theme 'cobalt' is not among the 3 dealt candidates; it is still a valid catalog theme

## Limits

- This plan is a grounded checklist, not a finished page and not an official Hallmark artifact.
- The 50 themes are material recipes: tokens, do-nots and build hints. The upstream screenshot per theme is not bundled.
- The 755 photo records are metadata only; no images are bundled and attribution stays the builder's duty.
- Static audit cannot judge contrast, rendered line length, fold visibility or inventiveness; those stay render/reviewer work.
