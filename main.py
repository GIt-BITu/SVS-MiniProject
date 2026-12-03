"""Application entrypoint for SVS Petri Net Reduction & Analysis."""

from __future__ import annotations

import sys

from ui import PetriNetApp


def main() -> int:
    app = PetriNetApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
