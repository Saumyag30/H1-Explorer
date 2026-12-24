"""Rotation-curve methods (spec 06). METHODS is the registry the server and the app read."""

from h1explorer.core.rotation.base import MethodResult, PointingSpectrum, RotationConstants, RotationMethod, RotationSettings
from h1explorer.core.rotation.outer import OuterSettings, run_outer
from h1explorer.core.rotation.references import REFERENCES, ReferenceCurve
from h1explorer.core.rotation.tangent import TangentSettings, run_erfc, run_threshold

_TANGENT_L = ((0.0, 90.0), (270.0, 360.0))

METHODS: dict[str, RotationMethod] = {m.key: m for m in (
    RotationMethod("tangent_erfc", "Tangent point, fitted edge",
                   "Fits an error-function edge to the fall-off at the terminal velocity.",
                   _TANGENT_L, (25.0, 75.0), ("McClure-Griffiths & Dickey 2016, ApJ 831, 124",), ("McClureGriffiths2016",), "tangent", TangentSettings, run_erfc),
    RotationMethod("tangent_threshold", "Tangent point, threshold edge",
                   "Takes the velocity where the line drops below a noise threshold. It reads high, by about 10 km/s for a 7 km/s wide edge.",
                   _TANGENT_L, (25.0, 75.0), ("Clemens 1985, ApJ 295, 422",), ("Clemens1985",), "tangent", TangentSettings, run_threshold),
    RotationMethod("outer_tracers", "Outer Galaxy, catalogue distances",
                   "Takes the distance from published objects in the beam and the velocity from your H I component.",
                   ((90.0, 270.0),), None, ("Xu et al. 2023, ApJ 947, 54, Table 1", "Russeil 2003, A&A 397, 133, Table 3",
                                            "Fich, Blitz & Stark 1989, ApJ 342, 272"), ("Xu2023", "Russeil2003", "Fich1989"), "outer", OuterSettings, run_outer),
)}

__all__ = ["METHODS", "REFERENCES", "MethodResult", "OuterSettings", "PointingSpectrum", "ReferenceCurve", "RotationConstants",
           "RotationMethod", "RotationSettings", "TangentSettings"]
