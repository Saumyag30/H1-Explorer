# 09 UI: shell, design system, shared components, state

> **Changed 2026-12-23 at saumya's request.** Sections 1 and 2 below describe the first layout. The app now has the Milky Way filling the
> whole page behind every step (`sky/SkyStage.tsx`), an icon dock on the left, one floating panel on the right that can be hidden, a strip of
> observations and the sky controls at the bottom, and pop-ups for tables, settings, flags and the folder picker. Fonts are Jost, IBM Plex Sans
> and IBM Plex Mono (bundled). Observations are named by Galactic position; the full file name is shown beside it. Data colours keep their meaning.

Folder: `frontend/src/`

## 1. Layout (desktop first, minimum 1280 x 720; works up to 4K)
```
+--------------------------------------------------------------------------------------+
| Top bar: app name | session name + data folder | Save state | Learn (21 cm) | Settings |
+-----------+--------------------------------------------------------+-----------------+
| Stepper   |                  Main canvas                           | Inspector       |
| (left)    |  step title, one-line purpose, Run button, status      | (right, 360 px, |
|           |  main visual(s): plots / sky / tables                  |  collapsible)   |
| 0 Session |                                                        |  - Settings     |
| 1 Files   |                                                        |  - Flags        |
| 2 Pointing|                                                        |  - How computed |
| 3 Learn   |                                                        |                 |
| 4 Process |                                                        |                 |
|  4a FFT   |                                                        |                 |
|  4b RFI   |                                                        |                 |
|  4c Masks |                                                        |                 |
|  4d Calib |                                                        |                 |
|  4e Line  |                                                        |                 |
| 5 Rotation|                                                        |                 |
| 6 Export  |                                                        |                 |
+-----------+--------------------------------------------------------+-----------------+
| Bottom bar: job progress (per job, cancel button) | flag counts (info/warn/error)    |
+--------------------------------------------------------------------------------------+
```
- Stepper items show status icons: not run, running (spinner), ok, warning (count), error, stale (dotted). Steps can be visited in any order once their inputs exist; locked steps say what is missing ("Choose hot and cold files first").
- Bottom navigation in the main canvas: "Back" and "Next: <next step name>" buttons, so the wizard feel is kept.
- Keyboard: Ctrl+Enter = Run current step, Ctrl+Z / Ctrl+Y = undo/redo settings, [ and ] = previous/next pointing, ? = shortcut list.

## 2. Design tokens (theme/tokens.ts)
- Dark theme default ("night sky"): background #0b0f17, surface #121826, surface-2 #1a2233, border #26304a, text #e6ebf5, muted #8b97b0.
- Accent (H I line, primary actions): #6ee7ff. Secondary: #a78bfa.
- Status: ok #34d399, info #60a5fa, warning #fbbf24, error #f87171, stale #94a3b8.
- Data series palette (colour-blind safe, fixed meaning across the app): hot load #f97316, cold load #3b82f6, sky #e6ebf5, baseline #a78bfa, mask fill rgba(248,113,113,0.15), DC band rgba(251,191,36,0.2), components #34d399, reference curves Clemens #fbbf24 / Eilers #60a5fa / Reid #f472b6, user points #6ee7ff.
- Light theme mirrors these with WCAG AA contrast. Validate palette with the dataviz skill's validator before coding.
- Typography: Inter (bundled woff2) for UI, JetBrains Mono (bundled) for numbers and formulas fallback. Numbers in tables right-aligned, tabular figures.
- Spacing scale 4/8/12/16/24/32 px. Radius 8 px. Motion: 150-250 ms ease-out; respect `prefers-reduced-motion` (animations pause, show static frames).

## 3. Shared components (components/)
| Component | Purpose |
| --- | --- |
| `StepHeader` | title, purpose sentence, Run button (disabled while its own job runs), status pill, last-run time |
| `SettingsPanel` | auto-generated from the step's settings JSON schema (served by the API): label, input (number with unit, select, toggle, range list editor, file picker), help tooltip, "?" opens long help, reset-to-default per field, changed fields highlighted, "unverified" badge where the spec says so |
| `FlagList` | grouped by level; each flag: title, message, target link (jumps to file/pointing), suggested action button when one exists (e.g. "Apply suggested spur mask") |
| `ProvenanceDrawer` | "How was this computed?": formula (KaTeX), inputs, settings diff, function name, references, run time |
| `NumberWithSource` | a value that on hover shows its formula and inputs; click opens ProvenanceDrawer |
| `PlotPanel` | Plotly wrapper: consistent theme, linked crosshair across stacked plots, toolbar (zoom reset, log/lin, units toggle MHz/kHz offset/km/s, export PNG/SVG, show data table) |
| `MaskOverlay` | shaded bands for edge, DC, spur and baseline windows on any spectrum plot; legend toggles |
| `PointingPicker` | list/carousel of pointings with l, b and status; arrow keys move |
| `DataTable` | sortable, filterable, column chooser, row flags, CSV copy |
| `JobProgress` | progress bar, message, cancel |
| `EmptyState` | explains what to do next |
| `Callout` | short explanation boxes ("Why mask the DC?") linking to the learning section |

## 4. Settings generation
The server exposes each settings model's JSON schema (`/api/session` includes them). The UI renders fields from schema properties: `title`, `description` (one-line help), `x-help` (markdown long help), `x-unit`, `x-unverified`, `x-reference`, min/max. No settings are hand-coded in the UI.

## 5. State (store/)
- `sessionStore`: Session, stale map, undo stack (server is the source of truth; store mirrors it).
- One store per step for view state only (selected pointing, plot zoom, which overlays are on).
- API client in `api/` generated from FastAPI's OpenAPI (`openapi-typescript`), plus an SSE hook `useJobEvents()`.

## 6. Animation timeline utility (education/timeline.ts)
A tiny deterministic timeline: `t` in seconds, a list of tracks with keyframes and easing; render functions are pure `(t, numbers) -> scene`. Controls: play/pause, scrub bar, speed 0.5x/1x/2x, chapter markers. Used by both SVG animations and the three.js scenes (passes `t` into the frame loop). No external animation library required (Motion/framer-motion, MIT, allowed for UI transitions only).

## 7. Accessibility
All controls keyboard reachable; plots have a "show data table" alternative; colour is never the only signal (flags also have icons and text); animations have captions.
