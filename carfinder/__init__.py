"""CarFinder — Australian car-flipping deal finder.

Scans public auction/classified listings, builds a comparables database,
scores underpriced cars on NET margin (after duty, fees, buyer's premium),
and alerts via Discord. Includes NSW/Tas dealer-licence compliance guardrails.

Self-contained package: no imports from the surrounding repository.
Run from the repo root:  python3 -m carfinder --help
"""

__version__ = "0.1.0"
