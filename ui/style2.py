"""Generation-2 design tokens — the organic glass language of the new set.

SOURCE OF TRUTH: `design/redesign2/REKOMENDASI-REDESIGN.md` (the agreed
generation-2 conversation; PNG artboards pending export). The gradual rule:
NEW surfaces adopt these tokens; the generation-1 navy surfaces keep their
palette until each one is re-skinned in its own stage.

These are the FIRST tokens of that set: the neutral-dark background, the
agreed accent colours, and the glass radius. Nothing here restyles an
existing widget — a consumer that wants generation-2 looks imports these
constants explicitly, so adoption stays a decision, not a leak.
"""
from __future__ import annotations

#: The generation-2 palette, by name, from the agreed conversation.
BG = '#171719'          # neutral dark — NOT the generation-1 navy
BLUE = '#4b9fff'
CYAN = '#7fd7ff'        # hologram/scan accents
ORANGE = '#ff6b00'
AMBER = '#ffcc00'
GREEN = '#00ff88'       # success / active / confirm
RED = '#ff5555'

#: Glass cards: rounded, blurred, a thin edge highlight — never sharp corners.
GLASS_RADIUS = 28
