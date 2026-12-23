import type { RefKey } from "../references";
import { captionIndex } from "../timeline";
import type { Chapter, SceneProps } from "../parts";

export const EVENTS: { year: string; title: string; text: string; caption: string; refs: RefKey[] }[] = [
  { year: "1944", title: "A prediction", text: "Hendrik van de Hulst, still a student, shows that hydrogen should emit at 21 cm. He presents it in Leiden on 15 April, and it is printed in 1945.", caption: "It starts with a prediction, made in the Netherlands during the war.", refs: ["vandehulst_bio", "ferriere2001"] },
  { year: "1951", title: "First detection, with a horn", text: "On 25 March, Harold Ewen and Edward Purcell detect the line at Harvard, with a horn antenna mounted outside a laboratory window.", caption: "Seven years later a horn antenna, a relative of yours, picks up the line.", refs: ["ewen1951", "nrao_horn"] },
  { year: "1951", title: "Confirmed twice", text: "C. A. Muller and Jan Oort detect it in the Netherlands on 11 May. W. N. Christiansen and J. V. Hindman confirm it from Sydney, by a cable dated 12 July.", caption: "Groups in the Netherlands and Australia confirm it within four months.", refs: ["muller1951", "wendt2008", "nrao_horn"] },
  { year: "1950s", title: "Mapping spiral arms", text: "Dutch and Australian surveys together chart hydrogen across the disk. The 1958 map by Oort, Kerr and Westerhout shows long spiral arms.", caption: "The line soon shows the spiral arms of our own Galaxy.", refs: ["christiansen1952", "oort1958"] },
  { year: "1985", title: "The Clemens curve", text: "D. P. Clemens publishes a detailed rotation curve of the Milky Way, one of the reference curves in this app.", caption: "A detailed rotation curve follows, which you can compare with your own.", refs: ["clemens1985"] },
  { year: "2005", title: "The LAB survey", text: "Surveys from Leiden, Argentina and Bonn are combined into one map of hydrogen over the whole sky, at a resolution of about 0.6°.", caption: "Three surveys are joined into a map of the entire sky.", refs: ["kalberla2005", "hi4pi2016"] },
  { year: "2016", title: "HI4PI", text: "Data from the Effelsberg and Parkes telescopes give an all-sky map more than twice as sharp. It is the hydrogen sky behind this app.", caption: "A sharper map of the whole sky follows. It is the hydrogen sky you see in this app.", refs: ["hi4pi2016"] },
];
const STEP = 5, captions = EVENTS.map((e, i) => ({ t: i * STEP, text: e.caption }));

function Scene({ t }: SceneProps) {
  const k = captionIndex(captions, t), shift = Math.min(t / STEP, EVENTS.length - 1);
  return <div className="history"><ol style={{ transform: `translateX(-${(shift + 0.5) * 300}px)` }}>{EVENTS.map((e, i) => <li key={i} className={i === k ? "on" : i < k ? "past" : undefined}><i /><b>{e.year}</b><h3>{e.title}</h3><p>{e.text}</p></li>)}</ol></div>;
}

export const history: Chapter = {
  id: "history", title: "How it was found", duration: EVENTS.length * STEP + 1, Scene, captions,
  text: () => [
    "The 21 cm line was predicted before anyone had looked for it. Early in 1944, Jan Oort in Leiden realised that a spectral line at radio wavelengths would make it possible to measure motions all across the Galaxy, even through dust. He asked a visiting student, Hendrik van de Hulst, to look for one, and hydrogen turned out to have it.",
    "The first detection came in the United States. Harold Ewen built the receiver and a horn antenna for his doctoral work, helped by a grant of 500 dollars. Rain ran down the horn into the laboratory, and students threw snowballs into it. The detection was still good enough for a paper in Nature. The Dutch result appeared in the same issue, together with a short report from Sydney.",
    "Within a few years, the line had become the main tool for studying the shape of our Galaxy. The method you use in this app, with tangent points and terminal velocities, goes back to that time.",
    "Your horn works on the same principle as Ewen's. The large difference is behind it. A small digital receiver now records millions of samples a second, and a computer turns them into a spectrum.",
  ],
  deepDives: [],
  link: { label: "Open the sky", step: "pointing" },
  refs: Array.from(new Set(EVENTS.flatMap((e) => e.refs))),
};
