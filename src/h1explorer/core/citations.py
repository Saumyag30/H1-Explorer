"""Papers and software the analysis rests on. The export writes the ones a session used to references.bib and methods.md."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Citation:
    key: str
    short: str          # in the running text
    full: str           # in the reference list
    bibtex: str


def _article(key: str, short: str, authors: str, title: str, journal: str, volume: int, page: str, year: int, names: str | None = None) -> Citation:
    bib = f"@article{{{key},\n  author = {{{authors}}},\n  title = {{{title}}},\n  journal = {{{journal}}},\n  volume = {{{volume}}},\n  pages = {{{page}}},\n  year = {{{year}}}\n}}"
    plain = (names or authors).replace("{", "").replace("}", "").replace('\\"', "").replace("\\&", "&")
    return Citation(key, short, f"{plain} {year}, {title}, {journal.replace(chr(92) + '&', '&')} {volume}, {page}", bib)


CITATIONS: dict[str, Citation] = {c.key: c for c in (
    _article("Welch1967", "Welch 1967", "Welch, P. D.", "The use of fast Fourier transform for the estimation of power spectra: a method based on time averaging over short, modified periodograms", "IEEE Transactions on Audio and Electroacoustics", 15, "70", 1967),
    _article("SavitzkyGolay1964", "Savitzky & Golay 1964", "Savitzky, A. and Golay, M. J. E.", "Smoothing and Differentiation of Data by Simplified Least Squares Procedures", "Analytical Chemistry", 36, "1627", 1964, "Savitzky, A. & Golay, M. J. E."),
    _article("Clemens1985", "Clemens 1985", "Clemens, D. P.", "Massachusetts-Stony Brook Galactic plane CO survey: the Galactic disk rotation curve", "ApJ", 295, "422", 1985),
    _article("Schoenrich2010", "Schönrich et al. 2010", 'Sch{\\"o}nrich, R. and Binney, J. and Dehnen, W.', "Local kinematics and the local standard of rest", "MNRAS", 403, "1829", 2010, "Schönrich, R., Binney, J. & Dehnen, W."),
    _article("McClureGriffiths2016", "McClure-Griffiths & Dickey 2016", "McClure-Griffiths, N. M. and Dickey, J. M.", "Milky Way Kinematics. II. A Uniform Inner Galaxy H I Terminal Velocity Curve", "ApJ", 831, "124", 2016, "McClure-Griffiths, N. M. & Dickey, J. M."),
    _article("Fich1989", "Fich et al. 1989", "Fich, M. and Blitz, L. and Stark, A. A.", "The rotation curve of the Milky Way to 2 R(0)", "ApJ", 342, "272", 1989, "Fich, M., Blitz, L. & Stark, A. A."),
    _article("Russeil2003", "Russeil 2003", "Russeil, D.", "Star-forming complexes and the spiral structure of our Galaxy", "A\\&A", 397, "133", 2003),
    _article("Xu2023", "Xu et al. 2023", "Xu, Y. and others", "What Does the Milky Way Look Like?", "ApJ", 947, "54", 2023, "Xu, Y., et al."),
    _article("Reid2019", "Reid et al. 2019", "Reid, M. J. and others", "Trigonometric Parallaxes of High-mass Star-forming Regions: Our View of the Milky Way", "ApJ", 885, "131", 2019, "Reid, M. J., et al."),
    _article("Eilers2019", "Eilers et al. 2019", "Eilers, A.-C. and Hogg, D. W. and Rix, H.-W. and Ness, M. K.", "The Circular Velocity Curve of the Milky Way from 5 to 25 kpc", "ApJ", 871, "120", 2019, "Eilers, A.-C., Hogg, D. W., Rix, H.-W. & Ness, M. K."),
    _article("Persic1996", "Persic et al. 1996", "Persic, M. and Salucci, P. and Stel, F.", "The universal rotation curve of spiral galaxies: I. The dark matter connection", "MNRAS", 281, "27", 1996, "Persic, M., Salucci, P. & Stel, F."),
    _article("HI4PI2016", "HI4PI Collaboration 2016", "{HI4PI Collaboration}", "HI4PI: A full-sky H I survey based on EBHIS and GASS", "A\\&A", 594, "A116", 2016),
    _article("astropy", "Astropy Collaboration 2022", "{Astropy Collaboration}", "The Astropy Project: Sustaining and Growing a Community-oriented Open-source Project and the Latest Major Release (v5.0) of the Core Package", "ApJ", 935, "167", 2022),
    _article("scipy", "Virtanen et al. 2020", "Virtanen, P. and others", "SciPy 1.0: fundamental algorithms for scientific computing in Python", "Nature Methods", 17, "261", 2020, "Virtanen, P., et al."),
    _article("numpy", "Harris et al. 2020", "Harris, C. R. and others", "Array programming with NumPy", "Nature", 585, "357", 2020, "Harris, C. R., et al."),
)}

CONSTANTS_CITATION = {"clemens85": "Clemens1985", "clemens85_10": "Clemens1985", "reid19": "Reid2019", "eilers19": "Eilers2019"}


def bibtex(keys: list[str]) -> str:
    return "\n\n".join(CITATIONS[k].bibtex for k in keys) + "\n"
