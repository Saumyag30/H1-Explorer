# 12 UI: "The 21 cm line" learning section

Folder: `frontend/src/education/`. Built with the timeline utility (09 section 6), SVG/Canvas for 2D and three.js for 3D. Each chapter: one animation (20-60 s, scrubbable, captions), a short text column (150-250 words, plain language, undergraduate level with "Go deeper" expandable boxes containing the equations), and a "Where this appears in your data" button that jumps to the matching app step with the selected pointing.

When a session is open, animations use real numbers from `/api/learn/numbers`: your observed l values, your measured peak velocities, your centre frequency, your band edges. Without a session they use example values (labelled "example").

## Chapters and storyboards
### 1. Hydrogen everywhere
Visual: zoom from the Milky Way image down through a gas cloud to single atoms (three.js particle field, 3 zoom stages). Caption numbers: hydrogen is about 74 % of ordinary matter by mass; typical cold H I density about 1-50 atoms per cm^3.
Go deeper: phases of the interstellar medium (cold and warm neutral medium).

### 2. The spin flip
Visual (SVG, 2D, key animation): proton and electron drawn as spheres with spin arrows. State A: spins parallel (slightly higher energy). The electron arrow flips to antiparallel; at the moment of flip a photon wave packet leaves, labelled lambda = 21.106 cm, f = 1420.405751768 MHz. Energy-level diagram beside it with the tiny gap (5.87 microelectronvolt) and a scale bar comparing with the Lyman-alpha gap (10.2 eV) to show how small it is.
Interactive: button "Flip" triggers the transition; a slider "time" shows a counter of how long one atom waits on average (about 11 million years) vs collisions.
Go deeper: hyperfine structure, F = 1 to F = 0, Einstein A = 2.87e-15 s^-1, magnetic dipole transition.

### 3. Rare per atom, bright in total
Visual: a column through the Galaxy filled with atoms; each blinks very rarely; speed-up control shows that with 10^20+ atoms per cm^2 column the line is always "on". Ends with a smooth spectrum line building up.
Go deeper: column density N_H = 1.823e18 x integral T_B dv (optically thin), shown with your own integrated intensity if available.

### 4. Doppler shift
Visual: a cloud moving toward and away from an observer; emitted wavefronts compress or stretch; a spectrum panel below shows the line moving left/right in frequency and velocity. Slider: cloud velocity -150 to +150 km/s; readout of f and v with the radio convention formula v = c (f0 - f)/f0.
Then: Earth's own motion (rotation 0.46 km/s at equator, orbit 30 km/s, Sun 20 km/s relative to LSR) as arrows, explaining the LSR correction with your file's numbers (barycentric + solar = total).

### 5. A rotating Galaxy seen from inside
Visual (three.js top-down disc, schematic spiral arms labelled "schematic"): stars and gas orbiting; the Sun marked at R0. A line of sight at longitude l from the Sun; points along it light up, each with its own line-of-sight velocity shown as an arrow; a live spectrum on the side builds from those velocities. The tangent point is highlighted where the line of sight touches the smallest circle; its velocity is the maximum (terminal) velocity. Slider for l (0-360); quadrants coloured; text changes in quadrants II/III ("no tangent point; distances needed").
Interactive: toggle "flat rotation curve" vs "solid body" vs "Keplerian" to see how the spectra and terminal velocities change; ties to the dark matter question in a Go deeper box.
Formulas: V_t = Theta(R) - V0 sin l, R = R0 sin l.

### 6. From antenna to spectrum
Visual: the horn collects radio waves; the SDR mixes 1420 MHz down to near 0 Hz (show a frequency axis sliding), samples I and Q (two sine waves 90 deg apart drawn as a spiral in the complex plane); a window of 2048 samples goes into an FFT box and a spectrum comes out; many spectra stack into a waterfall and average to reduce noise (noise shrinking as 1/sqrt(N), counter shows N).
Explains the DC spike (why zero-IF creates it), band edges (filter roll-off) and why hot/cold calibration turns arbitrary power into kelvin (two known temperatures define a straight line).
Uses your nfft, sample rate, centre frequency and DC velocity.

### 7. Reading a rotation curve
Visual: plot builds point by point from tangent points; then the Keplerian curve expected from visible matter alone is drawn falling; the gap is shaded "missing mass". References to Clemens 1985 and Eilers 2019.
Go deeper: why the outer Galaxy needs independent distances (masers, stars).

### 8. History (short, timeline strip)
1944 van de Hulst predicts the line; 1951 Ewen and Purcell detect it (Harvard horn antenna, a fitting link to your horn), followed within weeks by Muller and Oort (Netherlands) and Christiansen and Hindman (Australia); 1950s maps of spiral arms; 1985 Clemens rotation curve; LAB (2005) and HI4PI (2016) all-sky surveys. Each event a card with one sentence; no images unless licence-clear (public-domain photos only).
All dates and facts must be checked against sources before release (list in docs/references.bib).

## Implementation notes
- Each chapter is a module exporting `{id, title, duration, Scene(t, numbers), text, deepDives, links}`.
- Reduced-motion mode: static key frames with captions and step buttons.
- Captions also available as a transcript below the animation.
- Target performance: 60 fps on integrated graphics; particle counts scale down automatically if frame time > 20 ms.
- Tests: each chapter renders at t = 0, middle and end without errors (Vitest + jsdom for SVG, Playwright for three.js); numbers fallback when no session.

## As built (2026-12-23): where the text differs from the storyboards
Every number was checked against the sources in `docs/references.bib`; these statements were changed because of what the sources say.
- Hydrogen fraction: 70.4 % by mass and 90.8 % by number of interstellar matter (Ferriere 2001), instead of "74 % of ordinary matter".
- Cold H I density: 20-50 atoms per cm^3 (Ferriere 2001, table I), instead of 1-50.
- Einstein A: 2.85e-15 s^-1 (Ferriere 2001; Furlanetto 2019), instead of 2.87e-15. The mean wait of about 11 million years is unchanged.
- History: the Sydney confirmation is given by the date of its cable to Nature, 12 July 1951, because sources disagree on the day of detection. It came within four months of the first detection, not weeks.
- Chapter 7: "visible matter" is the bulge and the two stellar disks of Pouliasis et al. 2017, model I, which Eilers et al. 2019 also use. Its curve approaches a Keplerian one only far out; a pure Keplerian curve would be wrong inside the disk.
- Chapter 5 draws the disk in the frame that turns with the Sun from second 8 on. The drawn motion towards or away from the Sun is then exactly the velocity that is measured.
- Milky Way zoom: the bundled Gaia and HI4PI sky images (seen from inside), since no licence-clear outside view exists as a photograph.
