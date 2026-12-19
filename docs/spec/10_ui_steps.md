# 10 UI: screens for each step

Every screen has: StepHeader at the top, main visuals in the centre, Inspector (Settings / Flags / How computed) on the right, Back / Next at the bottom. Folder: `frontend/src/steps/`.

## Step 0: Session
Purpose line: "Choose your data folder and instrument."
- Welcome card when no session: buttons "New session", "Open session", "Try demo data". Recent sessions list (path, date, number of files).
- New session form:
  - Data folder: path field plus "Browse" (uses /api/fs/list; Windows drives listed at top level). Shows file count found as you type.
  - Session prefix: dropdown filled from the scan (e.g. Observation2, Observation3); "All".
  - Session name (default: prefix + date, e.g. `Observation2_2026-10-24`) and workspace folder: default `Documents\H1Explorer\sessions\<session name>`, editable. The data folder is only read, never written.
  - Instrument profile: dropdown; "View / edit" opens a profile editor (form generated from the profile schema) with each value's source note; "Save as new profile".
  - Constants set: dropdown (06 section 1) with a one-line note under each; LSR frame.
- Create -> goes to Step 1.

## Step 1: Observations
Purpose: "Check every file before processing."
- Summary strip: N sky, hot, cold, excluded; session date and UTC span; centre frequency and sample rate (with a warning chip if they differ between files).
- Timeline (Plotly, horizontal): each file as a bar from start to end time, coloured by role, flags as icons above. Click selects the row. Shows at a glance that calibrations were 10-45 min after sky files (CAL_FAR_IN_TIME).
- File table (DataTable) columns: include checkbox, role (editable select), file name (middle-truncated with tooltip), alt, az (editable; edited cells marked), UTC start, duration, fc (MHz), rate (MS/s), bits, CRC, flags. Row expansion shows: header fields with raw values, name-parse breakdown (which regex group gave which value), el > 90 rule applied or not, clip fraction (button "check samples").
- Hot/cold selection: if several candidates, a small chooser above the table with "nearest in time" preselected and the reason shown.
- Flags panel lists file flags; actions: "Exclude file", "Set role", "Use header time".
- Next button: "Next: where did we point?"

## Step 2: Pointing
Purpose: "From horn angles to the sky."
Layout: left 40 % = calculation; right 60 % = sky view (11). Toggle at top of sky: "Galactic sky" | "Equatorial sky" | "Local horizon".
- Calculation card for the selected pointing (PointingPicker above it):
  1. Inputs: file alt/az (as named) -> applied rule -> alt/az used; site lat/lon/height; mid time UTC (start + duration/2), shown with IST.
  2. Local sidereal time, hour angle.
  3. RA, Dec (ICRS) in h:m:s and degrees.
  4. l, b.
  5. LSR correction: barycentric part + solar part = total (km/s), with LSRK apex definition in a tooltip.
  6. Tangent check: "Tangent method possible: yes/no", R_t = R0 sin l.
  Each number is a NumberWithSource.
- Mini animation (optional toggle "Animate conversion"): the alt/az arrow on a horizon dome morphs onto the celestial sphere and then onto the galactic grid (1.5 s, uses the same three.js scene as the sky view).
- Table under the card: all pointings with alt, az, RA, Dec, l, b, LSR, Sun separation, flags.
- Flags: LOW_ALTITUDE, SUN_IN_BEAM, OFF_PLANE, COLD_FIELD_LOW_LAT.

## Step 3: Learn the 21 cm line
Opens the learning section (12) in the main canvas. Also reachable any time from the top bar; links from callouts deep-link to a chapter. Marked optional in the stepper ("skip" allowed).

## Step 4: Processing (five sub-steps; one Run button runs 4a-4e for all files; each sub-step can rerun alone)
Common: PointingPicker at the top to pick which file is shown; "Show all" option overlays all sky files.

### 4a Spectra (FFT)
- Top: waterfall (time vertical, frequency horizontal, colour = dB). Axis switch: MHz / kHz offset / km/s topocentric. Dropped seconds (RFI rows) shown as hatched rows.
- Bottom: time-averaged spectrum (dB), linked x-axis with the waterfall.
- Side: "What an FFT does" callout with a small live diagram: 2048 IQ samples -> window -> FFT -> one row of the waterfall (links to chapter 6 of 12).
- Settings: nfft, window, overlap, chunk length, time range (draggable on the waterfall).
- Shows the resolution line: "Channel width 1.17 kHz = 0.25 km/s".

### 4b RFI
- Per file: bar chart of band power per second with the threshold band; dropped seconds in red.
- Heat map of clipped cells (time x channel), fraction clipped per channel underneath.
- Numbers: seconds dropped, % cells clipped. Before/after average spectrum toggle.

### 4c Masks and instrument diagnostic
- Plot 1: hot, cold and selected sky raw spectra (dB).
- Plot 2: cold / smoothed hot ratio with annotations: DC step size, ripple period and amplitude, suggested spur ranges.
- MaskOverlay shows edge, DC and spur masks; masks are draggable on the plot (dragging updates the setting).
- Table: per sky file, fc, usable velocity range, DC velocity, whether DC is inside the expected emission range.
- Suggested spurs appear as dashed outlines with "Apply" buttons; never applied automatically.

### 4d Calibration
- Plot 1: hot (orange) and cold (blue) power, cold after local-H I removal (cyan dashed).
- Plot 2: gain G(f).
- Plot 3: T_rx(f) with median line and value.
- Cards: median T_rx, Y factor, T_hot and T_cold used (with "estimate" badge until marked measured).
- Formula box: G = (P_hot - P_cold)/(T_hot - T_cold); T_rx = P_cold/G - T_cold; T = P_on/G - T_rx.
- Sensitivity widget: sliders for T_hot and T_cold with live update of peak T and edge velocities for the selected pointing (03 section 4).

### 4e Final H I line
- Main plot: T (K) against v_LSR for the selected pointing. Layers: raw calibrated T (thin grey), baseline fit (purple), baseline windows (purple shading), masks (red/amber), final T_line (cyan, thick), components if enabled (green), smoothed vs unsmoothed toggle.
- Baseline windows editable by dragging on the plot; order slider 0-5; mode toggle auto/manual.
- Under the plot: residuals (data - baseline) in the windows, with rms value.
- Cards: l, b, LSR correction, rms, peak T and v, integrated intensity, N_H (thin assumption noted).
- "All pointings" view: small multiples grid (one mini spectrum per pointing, ordered by l) and a longitude-velocity image (l on x, v on y, colour = T) built from the pointings, which shows the Galaxy's rotation directly.
- The big reveal moment: first time the line appears after Run, animate it drawing from left to right (600 ms) with the caption "Neutral hydrogen at l = 47 deg".

## Step 5: Rotation curve
Purpose: "From the line to the rotation of the Milky Way."
- Left panel: choose pointings (checkbox list with l, b, and a mini spectrum) or an l range slider; recommended range 25-75 deg shaded with explanation.
- Method selector: cards per method with title, one-sentence idea, valid l range, references; invalid ones greyed with the reason.
- Constants selector and dV (LSR peculiar) field.
- Centre top: per-pointing edge view for the selected pointing: spectrum near the edge with threshold level, run, crossing, erfc fit curve and v0 with error band; outer method shows components, catalogue velocities as ticks, associated objects listed.
- Centre bottom: rotation curve plot, Theta vs R: user points (filled = unflagged, hollow = flagged) with error bars, reference curves (only the ones with matching constants solid, others dashed and labelled "different constants"), R0 marked. Hover shows the pointing, method, flags. Option: show Theta - reference residual panel underneath.
- Geometry inset (three.js or SVG): top-down Milky Way with the Sun, the selected line of sight, the tangent point (or the catalogue objects' positions for the outer method) and the circle of radius R. Updates as you hover points.
- Results table (06 section 9) with CSV copy.
- Flags: method-specific (DC_IN_FIT_WINDOW etc.).

## Step 6: Export
- Checklist of outputs (07 section 5) with toggles, output folder, "Export" button, progress, then "Open folder" button (server opens Explorer via `os.startfile` on Windows).
- Preview of methods.md text.
