/** Sources of the lesson. The same keys, with full entries, are in docs/references.bib (a test keeps them in step). */
export const REFS = {
  ferriere2001: "Ferrière 2001, The interstellar environment of our Galaxy, Rev. Mod. Phys. 73, 1031",
  furlanetto2019: "Furlanetto 2019, The fundamentals of the 21-cm line, arXiv:1909.13740",
  zygelman2006: "Zygelman 2006, Spin changing collisions of hydrogen, NASA LAW 2006, table 1",
  hi4pi2016: "HI4PI Collaboration 2016, A&A 594, A116",
  dickey1990: "Dickey & Lockman 1990, H I in the Galaxy, ARA&A 28, 215",
  nasa_earth: "NASA NSSDC, Earth Fact Sheet",
  clemens1985: "Clemens 1985, ApJ 295, 422",
  reid2019: "Reid et al. 2019, ApJ 885, 131",
  eilers2019: "Eilers et al. 2019, ApJ 871, 120",
  pouliasis2017: "Pouliasis, Di Matteo & Haywood 2017, A&A 598, A66, model I",
  xu2023: "Xu et al. 2023, ApJ 947, 54",
  ewen1951: "Ewen & Purcell 1951, Nature 168, 356",
  muller1951: "Muller & Oort 1951, Nature 168, 357",
  christiansen1952: "Christiansen & Hindman 1952, Aust. J. Sci. Res. A 5, 437",
  wendt2008: "Wendt, Orchiston & Slee 2008, J. Astron. Hist. Heritage 11, 185",
  nrao_horn: "NRAO Green Bank, The Ewen-Purcell horn antenna",
  vandehulst_bio: "Complete Dictionary of Scientific Biography, Hulst, Hendrik Christoffel van de",
  oort1958: "Oort, Kerr & Westerhout 1958, MNRAS 118, 379",
  kalberla2005: "Kalberla et al. 2005, A&A 440, 775",
} as const;
export type RefKey = keyof typeof REFS;
