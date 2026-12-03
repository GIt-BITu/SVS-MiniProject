"""Pure Python implementation of PNet based on the COPADS PNet whitepaper.

Reference:
    Chay, Z. E., Goh, B. F., & Ling, M. H. T.
    "PNet: A Python Library for Petri Net Modeling and Simulation."
    Colossus Technologies LLP / COPADS (https://github.com/mauriceling/copads).
"""

from .engine import OUROBOROS_NAME, Place, PNet

__all__ = ["PNet", "Place", "OUROBOROS_NAME"]
