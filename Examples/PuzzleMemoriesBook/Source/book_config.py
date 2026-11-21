"""Shared dimensions and texture layout for Puzzle Memories Book V2.

Units are metres. Both make_textures.py and build_book.py import this file, so the
UV layout and the texture atlas always agree.
"""
import math

# Book body
H = 0.300            # board height (head to tail)
W = 0.222            # board width (hinge to fore-edge)
TB = 0.004           # board / leather thickness
TP = 0.0140          # page block thickness per side
PAGE_OVERHANG = 0.009  # board overhang around the page block (head, tail, fore-edge)
N_SPINE = 8          # spine bones

# Centre-line distance between the two boards when closed
DC = 2 * TP + TB
# Flat spine width so that a regular N-segment half polygon spans DC exactly
S = DC * N_SPINE * math.sin(math.pi / (2 * N_SPINE))

# Leather atlas (outer wrap + plain leather + ribbon)
ATLAS = 2048
PX_PER_M = ATLAS / (2 * W + S)
WRAP_H = round(H * PX_PER_M)
COL_BACK = (0, round(W * PX_PER_M))
COL_SPINE = (COL_BACK[1], round((W + S) * PX_PER_M))
COL_FRONT = (COL_SPINE[1], ATLAS)
PLAIN_RECT = (0, WRAP_H + 8, 1536, ATLAS)          # x0, y0, x1, y1 in pixels
RIBBON_RECT = (1600, WRAP_H + 40, 1600 + 262, WRAP_H + 40 + 292)

# Paper atlas
PAPER = 1024
PAPER_FACE_ROWS = (0, 768)
PAPER_EDGE_ROWS = (776, 1024)
