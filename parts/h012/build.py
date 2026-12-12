"""Penthouse Balcony Ricochet

Original course by ~skyline-terrace-guild under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/31
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h012/build.py
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "blender"))
import course_studio as s
import math
from math import atan2, cos, pi, sin, sqrt, tau


# Each line describes one existing element in glTF metres (X, elevation, Z).
# Layout uses name, surface, centre and optional X/Y/Z/W quaternion, followed by
# block dimensions and bevel, drum length/radii/sides/axis/phase, or a panel
# with local vertices and triangles. The layout is editable without an old glTF.
LAYOUT = [
    ('block', 'baffle_brass_trim', 'BrushedDecoBrass', (1, 0.34, -2.5), None, (0.82, 0.06, 1.42), 0),
    ('block', 'baffle_cap', 'OiledDarkWalnut', (1, 0.62, -2.5), None, (0.88, 0.08, 1.48), 0.01),
    ('block', 'baffle_marble', 'HonedVeinedMarble', (1, 0.34, -2.5), None, (0.78, 0.5, 1.38), 0.012),
    ('block', 'baffle_plinth', 'HonedDarkBasalt', (1, 0.06, -2.5), None, (0.86, 0.16, 1.46), 0.01),
    ('block', 'baffle_screen_bar', 'BrushedDecoBrass', (1, 1.12, -2.5), None, (0.16, 0.05, 1.24), 0),
    ('block', 'baffle_screen_frame', 'ArtDecoBronze', (1, 1.12, -2.5), None, (0.14, 0.96, 1.24), 0.01),
    ('block', 'baffle_screen_glass', 'PenthouseSmokedGlass', (1, 1.12, -2.5), None, (0.06, 0.8, 1.08), 0),
    ('block', 'bb_black_plinth', 'NeroMarquinaMarble', (-3.469706, 0.2, -5.269706), (0, 0.38268346, 0, 0.92387956), (5.534012, 0.44, 0.62), 0.012),
    ('block', 'bb_brass_rail', 'BrushedDecoBrass', (-3.264645, 0.14, -5.064645), (0, 0.38268346, 0, 0.92387956), (5.254012, 0.08, 0.05), 0.006),
    ('block', 'bb_buttress_0', 'HonedDarkBasalt', (-5.534457, 0.54, -3.770639), (0, 0.38268346, 0, 0.92387956), (0.24, 1.08, 0.32), 0.01),
    ('block', 'bb_buttress_1', 'HonedDarkBasalt', (-4.403087, 0.54, -4.90201), (0, 0.38268346, 0, 0.92387956), (0.24, 1.08, 0.32), 0.01),
    ('block', 'bb_buttress_2', 'HonedDarkBasalt', (-3.10201, 0.54, -6.203086), (0, 0.38268346, 0, 0.92387956), (0.24, 1.08, 0.32), 0.01),
    ('block', 'bb_buttress_3', 'HonedDarkBasalt', (-1.970639, 0.54, -7.334457), (0, 0.38268346, 0, 0.92387956), (0.24, 1.08, 0.32), 0.01),
    ('block', 'bb_buttress_cap_0', 'BrushedDecoBrass', (-5.534457, 1.1, -3.770639), (0, 0.38268346, 0, 0.92387956), (0.28, 0.08, 0.36), 0.006),
    ('block', 'bb_buttress_cap_1', 'BrushedDecoBrass', (-4.403087, 1.1, -4.90201), (0, 0.38268346, 0, 0.92387956), (0.28, 0.08, 0.36), 0.006),
    ('block', 'bb_buttress_cap_2', 'BrushedDecoBrass', (-3.10201, 1.1, -6.203086), (0, 0.38268346, 0, 0.92387956), (0.28, 0.08, 0.36), 0.006),
    ('block', 'bb_buttress_cap_3', 'BrushedDecoBrass', (-1.970639, 1.1, -7.334457), (0, 0.38268346, 0, 0.92387956), (0.28, 0.08, 0.36), 0.006),
    ('block', 'bb_cornice_1', 'HonedDarkBasalt', (-3.483848, 3.04, -5.283848), (0, 0.38268346, 0, 0.92387956), (5.494012, 0.16, 0.68), 0.012),
    ('block', 'bb_crown_cap1', 'ArtDecoBronze', (-3.483848, 3.53, -5.283848), (0, 0.38268346, 0, 0.92387956), (3.54, 0.08, 0.64), 0.008),
    ('block', 'bb_crown_spire', 'BrushedDecoBrass', (-3.483848, 4.02, -5.283848), (0, 0.38268346, 0, 0.92387956), (0.76, 0.24, 0.44), 0.01),
    ('block', 'bb_crown_step1', 'HonedVeinedMarble', (-3.483848, 3.3, -5.283848), (0, 0.38268346, 0, 0.92387956), (3.4, 0.4, 0.58), 0.012),
    ('block', 'bb_crown_step2', 'NeroMarquinaMarble', (-3.483848, 3.74, -5.283848), (0, 0.38268346, 0, 0.92387956), (1.85, 0.36, 0.52), 0.012),
    ('block', 'bb_marble_main', 'HonedVeinedMarble', (-3.483848, 1.4, -5.283848), (0, 0.38268346, 0, 0.92387956), (5.314012, 1.98, 0.54), 0.015),
    ('block', 'bb_pil_strip_0', 'BrushedDecoBrass', (-5.004128, 1.58, -3.240309), (0, 0.38268346, 0, 0.92387956), (0.08, 3, 0.05), 0),
    ('block', 'bb_pil_strip_1', 'BrushedDecoBrass', (-3.872756, 1.77, -4.37168), (0, 0.38268346, 0, 0.92387956), (0.08, 3.38, 0.05), 0),
    ('block', 'bb_pil_strip_2', 'BrushedDecoBrass', (-2.57168, 1.77, -5.672757), (0, 0.38268346, 0, 0.92387956), (0.08, 3.38, 0.05), 0),
    ('block', 'bb_pil_strip_3', 'BrushedDecoBrass', (-1.440309, 1.58, -6.804127), (0, 0.38268346, 0, 0.92387956), (0.08, 3, 0.05), 0),
    ('block', 'bb_pilaster_0', 'ArtDecoBronze', (-5.237473, 1.58, -3.473655), (0, 0.38268346, 0, 0.92387956), (0.28, 3.16, 0.68), 0.012),
    ('block', 'bb_pilaster_1', 'ArtDecoBronze', (-4.106102, 1.77, -4.605025), (0, 0.38268346, 0, 0.92387956), (0.28, 3.54, 0.68), 0.012),
    ('block', 'bb_pilaster_2', 'ArtDecoBronze', (-2.805025, 1.77, -5.906102), (0, 0.38268346, 0, 0.92387956), (0.28, 3.54, 0.68), 0.012),
    ('block', 'bb_pilaster_3', 'ArtDecoBronze', (-1.673654, 1.58, -7.037473), (0, 0.38268346, 0, 0.92387956), (0.28, 3.16, 0.68), 0.012),
    ('block', 'bb_sconce_base_0', 'BrushedDecoBrass', (-5.15262, 3.24, -3.388802), (0, 0.38268346, 0, 0.92387956), (0.24, 0.16, 0.24), 0),
    ('block', 'bb_sconce_base_3', 'BrushedDecoBrass', (-1.588802, 3.24, -6.95262), (0, 0.38268346, 0, 0.92387956), (0.24, 0.16, 0.24), 0),
    ('drum', 'bb_sconce_cap_0', 'ArtDecoBronze', (-5.15262, 3.73, -3.388802), None, 0.14, 0.14, 0.02, 8, 1, -1.570796),
    ('drum', 'bb_sconce_cap_3', 'ArtDecoBronze', (-1.588802, 3.73, -6.95262), None, 0.14, 0.14, 0.02, 8, 1, -1.570796),
    ('drum', 'bb_sconce_gl_0', 'WarmArtDecoSconce', (-5.15262, 3.49, -3.388802), None, 0.34, 0.11, 0.13, 8, 1, -1.570796),
    ('drum', 'bb_sconce_gl_3', 'WarmArtDecoSconce', (-1.588802, 3.49, -6.95262), None, 0.34, 0.11, 0.13, 8, 1, -1.570796),
    ('block', 'bb_sub_base', 'HonedDarkBasalt', (-3.596985, -0.34, -5.396985), (0, 0.38268346, 0, 0.92387956), (6.174012, 0.8, 1.05), 0.015),
    ('block', 'bb_target_d1', 'NeroMarquinaMarble', (-3.285858, 1.4, -5.085858), (0, 0.38268346, 0, 0.92387956), (0.58, 0.58, 0.05), 0.008),
    ('block', 'bb_target_d2', 'BrushedDecoBrass', (-3.271716, 1.4, -5.071716), (0, 0.38268346, 0, 0.92387956), (0.34, 0.34, 0.05), 0.006),
    ('block', 'bb_target_h', 'BrushedDecoBrass', (-3.285858, 1.4, -5.085858), (0, 0.38268346, 0, 0.92387956), (1.1, 0.1, 0.04), 0),
    ('block', 'bb_target_v', 'BrushedDecoBrass', (-3.285858, 1.4, -5.085858), (0, 0.38268346, 0, 0.92387956), (0.1, 1.24, 0.04), 0),
    ('block', 'bb_transom_frame', 'ArtDecoBronze', (-3.483848, 2.66, -5.283848), (0, 0.38268346, 0, 0.92387956), (5.074012, 0.62, 0.56), 0.012),
    ('block', 'bb_transom_glass', 'PenthouseSmokedGlass', (-3.483848, 2.66, -5.283848), (0, 0.38268346, 0, 0.92387956), (4.894012, 0.46, 0.6), 0),
    ('block', 'bb_wall_sconce_b_0', 'BrushedDecoBrass', (-3.837401, 1.92, -4.336325), (0, 0.38268346, 0, 0.92387956), (0.14, 0.08, 0.1), 0),
    ('block', 'bb_wall_sconce_b_1', 'BrushedDecoBrass', (-2.536325, 1.92, -5.637401), (0, 0.38268346, 0, 0.92387956), (0.14, 0.08, 0.1), 0),
    ('block', 'bb_wall_sconce_g_0', 'WarmArtDecoSconce', (-3.823259, 2.12, -4.322183), (0, 0.38268346, 0, 0.92387956), (0.12, 0.34, 0.1), 0),
    ('block', 'bb_wall_sconce_g_1', 'WarmArtDecoSconce', (-2.522182, 2.12, -5.623259), (0, 0.38268346, 0, 0.92387956), (0.12, 0.34, 0.1), 0),
    ('block', 'bb_wall_sconce_t_0', 'ArtDecoBronze', (-3.837401, 2.31, -4.336325), (0, 0.38268346, 0, 0.92387956), (0.15, 0.06, 0.12), 0),
    ('block', 'bb_wall_sconce_t_1', 'ArtDecoBronze', (-2.536325, 2.31, -5.637401), (0, 0.38268346, 0, 0.92387956), (0.15, 0.06, 0.12), 0),
    ('drum', 'bumper_bollard_base', 'HonedDarkBasalt', (-2.1, 0.04, 2), None, 0.12, 0.4, 0.39, 16, 1, -1.570796),
    ('drum', 'bumper_bollard_body', 'NeroMarquinaMarble', (-2.1, 0.36, 2), None, 0.56, 0.38, 0.3648, 16, 1, -1.570796),
    ('drum', 'bumper_bollard_cap', 'ArtDecoBronze', (-2.1, 0.7, 2), None, 0.16, 0.4, 0.14, 16, 1, -1.570796),
    ('drum', 'bumper_bollard_fin', 'BrushedDecoBrass', (-2.1, 0.82, 2), None, 0.1, 0.05, 0.01, 8, 1, -1.570796),
    ('drum', 'bumper_bollard_ring_hi', 'BrushedDecoBrass', (-2.1, 0.575, 2), None, 0.07, 0.402, 0.402, 16, 1, -1.570796),
    ('drum', 'bumper_bollard_ring_lo', 'BrushedDecoBrass', (-2.1, 0.235, 2), None, 0.07, 0.398, 0.398, 16, 1, -1.570796),
    ('drum', 'bumper_brazier_base', 'HonedDarkBasalt', (-1.6, 0.04, -3), None, 0.12, 0.46, 0.45, 16, 1, -1.570796),
    ('drum', 'bumper_brazier_body', 'NeroMarquinaMarble', (-1.6, 0.36, -3), None, 0.56, 0.44, 0.4224, 16, 1, -1.570796),
    ('drum', 'bumper_brazier_fin', 'BrushedDecoBrass', (-1.6, 1.3, -3), None, 0.14, 0.04, 0.008, 6, 1, -1.570796),
    ('drum', 'bumper_brazier_glass', 'WarmArtDecoSconce', (-1.6, 0.87, -3), None, 0.34, 0.2552, 0.2904, 8, 1, -1.570796),
    ('drum', 'bumper_brazier_hood', 'ArtDecoBronze', (-1.6, 1.13, -3), None, 0.22, 0.3344, 0.06, 8, 1, -1.570796),
    ('drum', 'bumper_brazier_ring_hi', 'BrushedDecoBrass', (-1.6, 0.575, -3), None, 0.07, 0.462, 0.462, 16, 1, -1.570796),
    ('drum', 'bumper_brazier_ring_lo', 'BrushedDecoBrass', (-1.6, 0.235, -3), None, 0.07, 0.458, 0.458, 16, 1, -1.570796),
    ('drum', 'bumper_brazier_tray', 'ArtDecoBronze', (-1.6, 0.67, -3), None, 0.1, 0.48, 0.352, 12, 1, -1.570796),
    ('block', 'canopy_beam', 'ArtDecoBronze', (6.34, 2.66, -4.4), None, (0.34, 0.2, 4.7), 0.01),
    ('block', 'canopy_brace_0', 'ArtDecoBronze', (5.92, 2.4, -6.45), (0, 0, 0.33348709, 0.94275469), (0.96, 0.06, 0.06), 0),
    ('block', 'canopy_brace_1', 'ArtDecoBronze', (5.92, 2.4, -2.35), (0, 0, 0.33348709, 0.94275469), (0.96, 0.06, 0.06), 0),
    ('block', 'canopy_col_0', 'ArtDecoBronze', (6.34, 1.54, -6.45), None, (0.22, 2.16, 0.22), 0.01),
    ('block', 'canopy_col_1', 'ArtDecoBronze', (6.34, 1.54, -2.35), None, (0.22, 2.16, 0.22), 0.01),
    ('block', 'canopy_col_trim_0', 'BrushedDecoBrass', (6.34, 1.54, -6.45), None, (0.25, 0.08, 0.25), 0),
    ('block', 'canopy_col_trim_1', 'BrushedDecoBrass', (6.34, 1.54, -2.35), None, (0.25, 0.08, 0.25), 0),
    ('block', 'canopy_fascia', 'ArtDecoBronze', (5.92, 2.74, -4.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.09, 4.8), 0.008),
    ('block', 'canopy_glass', 'PenthouseSmokedGlass', (5.92, 2.77, -4.4), (0, 0, 0.03998933, 0.99920017), (1.2, 0.04, 4.56), 0),
    ('block', 'canopy_ped_0', 'HonedDarkBasalt', (6.34, 0.24, -6.45), None, (0.48, 0.56, 0.48), 0.012),
    ('block', 'canopy_ped_1', 'HonedDarkBasalt', (6.34, 0.24, -2.35), None, (0.48, 0.56, 0.48), 0.012),
    ('drum', 'canopy_pend_cap_0', 'BrushedDecoBrass', (5.84, 2.38, -5.4), None, 0.08, 0.14, 0.03, 8, 1, -1.570796),
    ('drum', 'canopy_pend_cap_1', 'BrushedDecoBrass', (5.84, 2.38, -3.4), None, 0.08, 0.14, 0.03, 8, 1, -1.570796),
    ('drum', 'canopy_pend_gl_0', 'WarmArtDecoSconce', (5.84, 2.255, -5.4), None, 0.19, 0.1, 0.11, 8, 1, -1.570796),
    ('drum', 'canopy_pend_gl_1', 'WarmArtDecoSconce', (5.84, 2.255, -3.4), None, 0.19, 0.1, 0.11, 8, 1, -1.570796),
    ('drum', 'canopy_pend_rod_0', 'ArtDecoBronze', (5.84, 2.56, -5.4), None, 0.36, 0.016, 0.016, 6, 1, -1.570796),
    ('drum', 'canopy_pend_rod_1', 'ArtDecoBronze', (5.84, 2.56, -3.4), None, 0.36, 0.016, 0.016, 6, 1, -1.570796),
    ('block', 'canopy_rib_0', 'BrushedDecoBrass', (5.92, 2.78, -6.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.07, 0.06), 0),
    ('block', 'canopy_rib_1', 'BrushedDecoBrass', (5.92, 2.78, -5.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.07, 0.06), 0),
    ('block', 'canopy_rib_2', 'BrushedDecoBrass', (5.92, 2.78, -4.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.07, 0.06), 0),
    ('block', 'canopy_rib_3', 'BrushedDecoBrass', (5.92, 2.78, -3.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.07, 0.06), 0),
    ('block', 'canopy_rib_4', 'BrushedDecoBrass', (5.92, 2.78, -2.4), (0, 0, 0.03998933, 0.99920017), (1.36, 0.07, 0.06), 0),
    ('drum', 'lantern_0_finial', 'BrushedDecoBrass', (-5.52, 1.93, 9.08), None, 0.1, 0.028, 0.006, 6, 1, -1.570796),
    ('block', 'lantern_0_glass', 'WarmArtDecoSconce', (-5.52, 1.56, 9.08), None, (0.2, 0.28, 0.2), 0),
    ('panel', 'lantern_0_hood', 'ArtDecoBronze', (-5.52, 1.8, 9.08), (0, -0.38268346, 0, 0.92387956), [
        (0, -0.1, -0.22), (0, 0.1, -0.03), (0.22, -0.1, 0), (0.03, 0.1, 0),
        (0, -0.1, 0.22), (0, 0.1, 0.03), (-0.22, -0.1, 0), (-0.03, 0.1, 0),
    ], [
        0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 3, 1, 7, 3, 7, 5, 4, 5, 7, 4, 7, 6, 6, 7, 1,
        6, 1, 0, 0, 2, 4, 0, 4, 6,
    ]),
    ('block', 'lantern_0_ped', 'HonedDarkBasalt', (-5.52, 0.14, 9.08), None, (0.38, 0.38, 0.38), 0.016),
    ('block', 'lantern_0_ped_cap', 'HonedVeinedMarble', (-5.52, 0.34, 9.08), None, (0.44, 0.06, 0.44), 0.01),
    ('drum', 'lantern_0_post', 'ArtDecoBronze', (-5.52, 0.88, 9.08), None, 1.04, 0.052, 0.046, 8, 1, -1.570796),
    ('block', 'lantern_0_tray', 'BrushedDecoBrass', (-5.52, 1.4, 9.08), None, (0.26, 0.05, 0.26), 0.008),
    ('drum', 'lantern_1_finial', 'BrushedDecoBrass', (-0.48, 1.93, 9.08), None, 0.1, 0.028, 0.006, 6, 1, -1.570796),
    ('block', 'lantern_1_glass', 'WarmArtDecoSconce', (-0.48, 1.56, 9.08), None, (0.2, 0.28, 0.2), 0),
    ('panel', 'lantern_1_hood', 'ArtDecoBronze', (-0.48, 1.8, 9.08), (0, -0.38268346, 0, 0.92387956), [
        (0, -0.1, -0.22), (0, 0.1, -0.03), (0.22, -0.1, 0), (0.03, 0.1, 0),
        (0, -0.1, 0.22), (0, 0.1, 0.03), (-0.22, -0.1, 0), (-0.03, 0.1, 0),
    ], [
        0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 3, 1, 7, 3, 7, 5, 4, 5, 7, 4, 7, 6, 6, 7, 1,
        6, 1, 0, 0, 2, 4, 0, 4, 6,
    ]),
    ('block', 'lantern_1_ped', 'HonedDarkBasalt', (-0.48, 0.14, 9.08), None, (0.38, 0.38, 0.38), 0.016),
    ('block', 'lantern_1_ped_cap', 'HonedVeinedMarble', (-0.48, 0.34, 9.08), None, (0.44, 0.06, 0.44), 0.01),
    ('drum', 'lantern_1_post', 'ArtDecoBronze', (-0.48, 0.88, 9.08), None, 1.04, 0.052, 0.046, 8, 1, -1.570796),
    ('block', 'lantern_1_tray', 'BrushedDecoBrass', (-0.48, 1.4, 9.08), None, (0.26, 0.05, 0.26), 0.008),
    ('drum', 'lantern_2_finial', 'BrushedDecoBrass', (6.28, 1.93, -1.48), None, 0.1, 0.028, 0.006, 6, 1, -1.570796),
    ('block', 'lantern_2_glass', 'WarmArtDecoSconce', (6.28, 1.56, -1.48), None, (0.2, 0.28, 0.2), 0),
    ('panel', 'lantern_2_hood', 'ArtDecoBronze', (6.28, 1.8, -1.48), (0, -0.38268346, 0, 0.92387956), [
        (0, -0.1, -0.22), (0, 0.1, -0.03), (0.22, -0.1, 0), (0.03, 0.1, 0),
        (0, -0.1, 0.22), (0, 0.1, 0.03), (-0.22, -0.1, 0), (-0.03, 0.1, 0),
    ], [
        0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 3, 1, 7, 3, 7, 5, 4, 5, 7, 4, 7, 6, 6, 7, 1,
        6, 1, 0, 0, 2, 4, 0, 4, 6,
    ]),
    ('block', 'lantern_2_ped', 'HonedDarkBasalt', (6.28, 0.14, -1.48), None, (0.38, 0.38, 0.38), 0.016),
    ('block', 'lantern_2_ped_cap', 'HonedVeinedMarble', (6.28, 0.34, -1.48), None, (0.44, 0.06, 0.44), 0.01),
    ('drum', 'lantern_2_post', 'ArtDecoBronze', (6.28, 0.88, -1.48), None, 1.04, 0.052, 0.046, 8, 1, -1.570796),
    ('block', 'lantern_2_tray', 'BrushedDecoBrass', (6.28, 1.4, -1.48), None, (0.26, 0.05, 0.26), 0.008),
    ('drum', 'lantern_3_finial', 'BrushedDecoBrass', (6.28, 1.93, -7.28), None, 0.1, 0.028, 0.006, 6, 1, -1.570796),
    ('block', 'lantern_3_glass', 'WarmArtDecoSconce', (6.28, 1.56, -7.28), None, (0.2, 0.28, 0.2), 0),
    ('panel', 'lantern_3_hood', 'ArtDecoBronze', (6.28, 1.8, -7.28), (0, -0.38268346, 0, 0.92387956), [
        (0, -0.1, -0.22), (0, 0.1, -0.03), (0.22, -0.1, 0), (0.03, 0.1, 0),
        (0, -0.1, 0.22), (0, 0.1, 0.03), (-0.22, -0.1, 0), (-0.03, 0.1, 0),
    ], [
        0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 3, 1, 7, 3, 7, 5, 4, 5, 7, 4, 7, 6, 6, 7, 1,
        6, 1, 0, 0, 2, 4, 0, 4, 6,
    ]),
    ('block', 'lantern_3_ped', 'HonedDarkBasalt', (6.28, 0.14, -7.28), None, (0.38, 0.38, 0.38), 0.016),
    ('block', 'lantern_3_ped_cap', 'HonedVeinedMarble', (6.28, 0.34, -7.28), None, (0.44, 0.06, 0.44), 0.01),
    ('drum', 'lantern_3_post', 'ArtDecoBronze', (6.28, 0.88, -7.28), None, 1.04, 0.052, 0.046, 8, 1, -1.570796),
    ('block', 'lantern_3_tray', 'BrushedDecoBrass', (6.28, 1.4, -7.28), None, (0.26, 0.05, 0.26), 0.008),
    ('block', 'perimeter_wall_0_body', 'PenthouseLimestone', (-3, 0.17, 8.8), None, (4.56, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_0_cap', 'OiledDarkWalnut', (-3, 0.368, 8.8), None, (4.6, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_0_plinth', 'HonedDarkBasalt', (-3, 0.04, 8.8), None, (4.59, 0.1, 0.28), 0.01),
    ('block', 'perimeter_wall_1_body', 'PenthouseLimestone', (-0.8, 0.17, 4.5), (0, 0.70710683, 0, 0.70710683), (8.76, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_1_cap', 'OiledDarkWalnut', (-0.8, 0.368, 4.5), (0, 0.70710683, 0, 0.70710683), (8.8, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_1_plinth', 'HonedDarkBasalt', (-0.8, 0.04, 4.5), (0, 0.70710683, 0, 0.70710683), (8.79, 0.1, 0.28), 0.01),
    ('block', 'perimeter_wall_2_body', 'PenthouseLimestone', (0.2, 0.17, -0.8), (0, 0.38268346, 0, 0.92387956), (2.988428, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_2_cap', 'OiledDarkWalnut', (0.2, 0.368, -0.8), (0, 0.38268346, 0, 0.92387956), (3.028428, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_2_plinth', 'HonedDarkBasalt', (0.2, 0.04, -0.8), (0, 0.38268346, 0, 0.92387956), (3.018428, 0.1, 0.28), 0.01),
    ('block', 'perimeter_wall_3_body', 'PenthouseLimestone', (3.6, 0.17, -1.8), None, (4.96, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_3_cap', 'OiledDarkWalnut', (3.6, 0.368, -1.8), None, (5, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_3_plinth', 'HonedDarkBasalt', (3.6, 0.04, -1.8), None, (4.99, 0.1, 0.28), 0.01),
    ('block', 'perimeter_wall_4_body', 'PenthouseLimestone', (6, 0.17, -4.4), (0, 0.70710683, 0, 0.70710683), (5.36, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_4_cap', 'OiledDarkWalnut', (6, 0.368, -4.4), (0, 0.70710683, 0, 0.70710683), (5.4, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_4_plinth', 'HonedDarkBasalt', (6, 0.04, -4.4), (0, 0.70710683, 0, 0.70710683), (5.39, 0.1, 0.28), 0.01),
    ('block', 'perimeter_wall_5_body', 'PenthouseLimestone', (2.3, 0.17, -7), (0, 1, 0, 4e-08), (7.56, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_5_cap', 'OiledDarkWalnut', (2.3, 0.368, -7), (0, 1, 0, 4e-08), (7.6, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_5_plinth', 'HonedDarkBasalt', (2.3, 0.04, -7), (0, 1, 0, 4e-08), (7.59, 0.1, 0.28), 0.01),
    # The long west wall is present in the original scorecard. Complete
    # the corresponding rail on the artwork beside the first stretch.
    ('block', 'perimeter_wall_7_body', 'PenthouseLimestone', (-5.2, .17, 2.8), None, (.24, .34, 12.16), .012),
    ('block', 'perimeter_wall_7_cap', 'OiledDarkWalnut', (-5.2, .368, 2.8), None, (.294, .056, 12.2), .008),
    ('block', 'perimeter_wall_7_plinth', 'HonedDarkBasalt', (-5.2, .04, 2.8), None, (.28, .10, 12.19), .01),
    ('block', 'perimeter_wall_6_body', 'PenthouseLimestone', (-3.3, 0.17, -5.1), (0, -0.92387956, 0, 0.38268346), (5.534012, 0.34, 0.24), 0.012),
    ('block', 'perimeter_wall_6_cap', 'OiledDarkWalnut', (-3.3, 0.368, -5.1), (0, -0.92387956, 0, 0.38268346), (5.574012, 0.056, 0.294), 0.008),
    ('block', 'perimeter_wall_6_plinth', 'HonedDarkBasalt', (-3.3, 0.04, -5.1), (0, -0.92387956, 0, 0.38268346), (5.564012, 0.1, 0.28), 0.01),
    ('block', 'planter_0_band', 'BrushedDecoBrass', (-5.52, 0.24, 3.2), None, (0.625, 0.05, 0.625), 0),
    ('block', 'planter_0_base', 'HonedDarkBasalt', (-5.52, 0.006, 3.2), None, (0.68, 0.11, 0.68), 0.012),
    ('block', 'planter_0_body', 'HonedVeinedMarble', (-5.52, 0.218, 3.2), None, (0.6, 0.36, 0.6), 0.014),
    ('drum', 'planter_0_bush_hi', 'BoxwoodOlive', (-5.52, 0.73, 3.2), None, 0.18, 0.18, 0.04, 10, 1, -1.570796),
    ('drum', 'planter_0_bush_lo', 'BoxwoodDeep', (-5.52, 0.558, 3.2), None, 0.24, 0.24, 0.15, 10, 1, -1.570796),
    ('block', 'planter_0_rim', 'HonedDarkBasalt', (-5.52, 0.415, 3.2), None, (0.68, 0.064, 0.68), 0.01),
    ('block', 'planter_0_soil', 'OiledDarkWalnut', (-5.52, 0.435, 3.2), None, (0.52, 0.036, 0.52), 0),
    ('block', 'planter_1_band', 'BrushedDecoBrass', (-0.38, 0.24, 0.44), None, (0.625, 0.05, 0.625), 0),
    ('block', 'planter_1_base', 'HonedDarkBasalt', (-0.38, 0.006, 0.44), None, (0.68, 0.11, 0.68), 0.012),
    ('block', 'planter_1_body', 'HonedVeinedMarble', (-0.38, 0.218, 0.44), None, (0.6, 0.36, 0.6), 0.014),
    ('drum', 'planter_1_bush_hi', 'BoxwoodOlive', (-0.38, 0.73, 0.44), None, 0.18, 0.18, 0.04, 10, 1, -1.570796),
    ('drum', 'planter_1_bush_lo', 'BoxwoodDeep', (-0.38, 0.558, 0.44), None, 0.24, 0.24, 0.15, 10, 1, -1.570796),
    ('block', 'planter_1_rim', 'HonedDarkBasalt', (-0.38, 0.415, 0.44), None, (0.68, 0.064, 0.68), 0.01),
    ('block', 'planter_1_soil', 'OiledDarkWalnut', (-0.38, 0.435, 0.44), None, (0.52, 0.036, 0.52), 0),
    ('block', 'planter_2_band', 'BrushedDecoBrass', (3.4, 0.24, -1.48), None, (0.625, 0.05, 0.625), 0),
    ('block', 'planter_2_base', 'HonedDarkBasalt', (3.4, 0.006, -1.48), None, (0.68, 0.11, 0.68), 0.012),
    ('block', 'planter_2_body', 'HonedVeinedMarble', (3.4, 0.218, -1.48), None, (0.6, 0.36, 0.6), 0.014),
    ('drum', 'planter_2_bush_hi', 'BoxwoodOlive', (3.4, 0.73, -1.48), None, 0.18, 0.18, 0.04, 10, 1, -1.570796),
    ('drum', 'planter_2_bush_lo', 'BoxwoodDeep', (3.4, 0.558, -1.48), None, 0.24, 0.24, 0.15, 10, 1, -1.570796),
    ('block', 'planter_2_rim', 'HonedDarkBasalt', (3.4, 0.415, -1.48), None, (0.68, 0.064, 0.68), 0.01),
    ('block', 'planter_2_soil', 'OiledDarkWalnut', (3.4, 0.435, -1.48), None, (0.52, 0.036, 0.52), 0),
    ('block', 'planter_3_band', 'BrushedDecoBrass', (2.2, 0.24, -7.32), None, (0.625, 0.05, 0.625), 0),
    ('block', 'planter_3_base', 'HonedDarkBasalt', (2.2, 0.006, -7.32), None, (0.68, 0.11, 0.68), 0.012),
    ('block', 'planter_3_body', 'HonedVeinedMarble', (2.2, 0.218, -7.32), None, (0.6, 0.36, 0.6), 0.014),
    ('drum', 'planter_3_bush_hi', 'BoxwoodOlive', (2.2, 0.73, -7.32), None, 0.18, 0.18, 0.04, 10, 1, -1.570796),
    ('drum', 'planter_3_bush_lo', 'BoxwoodDeep', (2.2, 0.558, -7.32), None, 0.24, 0.24, 0.15, 10, 1, -1.570796),
    ('block', 'planter_3_rim', 'HonedDarkBasalt', (2.2, 0.415, -7.32), None, (0.68, 0.064, 0.68), 0.01),
    ('block', 'planter_3_soil', 'OiledDarkWalnut', (2.2, 0.435, -7.32), None, (0.52, 0.036, 0.52), 0),
    ('block', 'rail_in_diag_bot', 'ArtDecoBronze', (0.525, 0.2, -0.64), (0, 0.36367109, 0, 0.93152744), (2.243412, 0.028, 0.028), 0),
    ('block', 'rail_in_diag_mid', 'BrushedDecoBrass', (0.525, 0.46, -0.64), (0, 0.36367109, 0, 0.93152744), (2.243412, 0.028, 0.028), 0),
    ('block', 'rail_in_diag_p0', 'ArtDecoBronze', (-0.3, 0.34, 0.12), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_diag_p1', 'ArtDecoBronze', (0.52, 0.34, -0.64), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_diag_p2', 'ArtDecoBronze', (1.35, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_diag_pc0', 'BrushedDecoBrass', (-0.3, 0.76, 0.12), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_diag_pc1', 'BrushedDecoBrass', (0.52, 0.76, -0.64), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_diag_pc2', 'BrushedDecoBrass', (1.35, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_diag_top', 'ArtDecoBronze', (0.525, 0.72, -0.64), (0, 0.36367109, 0, 0.93152744), (2.243412, 0.05, 0.056), 0),
    ('block', 'rail_in_e_bot', 'ArtDecoBronze', (-0.4, 0.2, 4.8), (0, 0.70710683, 0, 0.70710683), (7.8, 0.028, 0.028), 0),
    ('block', 'rail_in_e_mid', 'BrushedDecoBrass', (-0.4, 0.46, 4.8), (0, 0.70710683, 0, 0.70710683), (7.8, 0.028, 0.028), 0),
    ('block', 'rail_in_e_p0', 'ArtDecoBronze', (-0.4, 0.34, 8.7), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_e_p1', 'ArtDecoBronze', (-0.4, 0.34, 4.8), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_e_p2', 'ArtDecoBronze', (-0.4, 0.34, 0.9), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_in_e_pc0', 'BrushedDecoBrass', (-0.4, 0.76, 8.7), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_e_pc1', 'BrushedDecoBrass', (-0.4, 0.76, 4.8), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_e_pc2', 'BrushedDecoBrass', (-0.4, 0.76, 0.9), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_in_e_top', 'ArtDecoBronze', (-0.4, 0.72, 4.8), (0, 0.70710683, 0, 0.70710683), (7.8, 0.05, 0.056), 0),
    ('block', 'rail_n_cup2_bot', 'ArtDecoBronze', (4.3, 0.2, -7.4), None, (3.3, 0.028, 0.028), 0),
    ('block', 'rail_n_cup2_mid', 'BrushedDecoBrass', (4.3, 0.46, -7.4), None, (3.3, 0.028, 0.028), 0),
    ('block', 'rail_n_cup2_p0', 'ArtDecoBronze', (2.65, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup2_p1', 'ArtDecoBronze', (4.35, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup2_p2', 'ArtDecoBronze', (5.95, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup2_pc0', 'BrushedDecoBrass', (2.65, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup2_pc1', 'BrushedDecoBrass', (4.35, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup2_pc2', 'BrushedDecoBrass', (5.95, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup2_top', 'ArtDecoBronze', (4.3, 0.72, -7.4), None, (3.3, 0.05, 0.056), 0),
    ('block', 'rail_n_cup_bot', 'ArtDecoBronze', (0.25, 0.2, -7.4), None, (3, 0.028, 0.028), 0),
    ('block', 'rail_n_cup_mid', 'BrushedDecoBrass', (0.25, 0.46, -7.4), None, (3, 0.028, 0.028), 0),
    ('block', 'rail_n_cup_p0', 'ArtDecoBronze', (-1.25, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup_p1', 'ArtDecoBronze', (0.3, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup_p2', 'ArtDecoBronze', (1.75, 0.34, -7.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_n_cup_pc0', 'BrushedDecoBrass', (-1.25, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup_pc1', 'BrushedDecoBrass', (0.3, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup_pc2', 'BrushedDecoBrass', (1.75, 0.76, -7.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_n_cup_top', 'ArtDecoBronze', (0.25, 0.72, -7.4), None, (3, 0.05, 0.056), 0),
    ('block', 'rail_s_cup2_bot', 'ArtDecoBronze', (4.9, 0.2, -1.4), None, (2.1, 0.028, 0.028), 0),
    ('block', 'rail_s_cup2_mid', 'BrushedDecoBrass', (4.9, 0.46, -1.4), None, (2.1, 0.028, 0.028), 0),
    ('block', 'rail_s_cup2_p0', 'ArtDecoBronze', (3.85, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup2_p1', 'ArtDecoBronze', (4.9, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup2_p2', 'ArtDecoBronze', (5.95, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup2_pc0', 'BrushedDecoBrass', (3.85, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup2_pc1', 'BrushedDecoBrass', (4.9, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup2_pc2', 'BrushedDecoBrass', (5.95, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup2_top', 'ArtDecoBronze', (4.9, 0.72, -1.4), None, (2.1, 0.05, 0.056), 0),
    ('block', 'rail_s_cup_bot', 'ArtDecoBronze', (2.15, 0.2, -1.4), None, (1.6, 0.028, 0.028), 0),
    ('block', 'rail_s_cup_mid', 'BrushedDecoBrass', (2.15, 0.46, -1.4), None, (1.6, 0.028, 0.028), 0),
    ('block', 'rail_s_cup_p0', 'ArtDecoBronze', (1.35, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup_p1', 'ArtDecoBronze', (2.15, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup_p2', 'ArtDecoBronze', (2.95, 0.34, -1.4), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_s_cup_pc0', 'BrushedDecoBrass', (1.35, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup_pc1', 'BrushedDecoBrass', (2.15, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup_pc2', 'BrushedDecoBrass', (2.95, 0.76, -1.4), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_s_cup_top', 'ArtDecoBronze', (2.15, 0.72, -1.4), None, (1.6, 0.05, 0.056), 0),
    ('block', 'rail_w_hi_bot', 'ArtDecoBronze', (-5.6, 0.2, -0.15), (0, 0.70710683, 0, 0.70710683), (5.8, 0.028, 0.028), 0),
    ('block', 'rail_w_hi_mid', 'BrushedDecoBrass', (-5.6, 0.46, -0.15), (0, 0.70710683, 0, 0.70710683), (5.8, 0.028, 0.028), 0),
    ('block', 'rail_w_hi_p0', 'ArtDecoBronze', (-5.6, 0.34, 2.75), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_hi_p1', 'ArtDecoBronze', (-5.6, 0.34, -0.15), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_hi_p2', 'ArtDecoBronze', (-5.6, 0.34, -3.05), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_hi_pc0', 'BrushedDecoBrass', (-5.6, 0.76, 2.75), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_hi_pc1', 'BrushedDecoBrass', (-5.6, 0.76, -0.15), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_hi_pc2', 'BrushedDecoBrass', (-5.6, 0.76, -3.05), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_hi_top', 'ArtDecoBronze', (-5.6, 0.72, -0.15), (0, 0.70710683, 0, 0.70710683), (5.8, 0.05, 0.056), 0),
    ('block', 'rail_w_lo_bot', 'ArtDecoBronze', (-5.6, 0.2, 6.175), (0, 0.70710683, 0, 0.70710683), (5.05, 0.028, 0.028), 0),
    ('block', 'rail_w_lo_mid', 'BrushedDecoBrass', (-5.6, 0.46, 6.175), (0, 0.70710683, 0, 0.70710683), (5.05, 0.028, 0.028), 0),
    ('block', 'rail_w_lo_p0', 'ArtDecoBronze', (-5.6, 0.34, 8.7), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_lo_p1', 'ArtDecoBronze', (-5.6, 0.34, 6.15), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_lo_p2', 'ArtDecoBronze', (-5.6, 0.34, 3.65), None, (0.052, 0.8, 0.052), 0),
    ('block', 'rail_w_lo_pc0', 'BrushedDecoBrass', (-5.6, 0.76, 8.7), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_lo_pc1', 'BrushedDecoBrass', (-5.6, 0.76, 6.15), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_lo_pc2', 'BrushedDecoBrass', (-5.6, 0.76, 3.65), None, (0.075, 0.045, 0.075), 0),
    ('block', 'rail_w_lo_top', 'ArtDecoBronze', (-5.6, 0.72, 6.175), (0, 0.70710683, 0, 0.70710683), (5.05, 0.05, 0.056), 0),
    ('panel', 'rooftop_basalt_base', 'HonedDarkBasalt', (0.4, -0.54, 0.9), None, [
        (-6.32, -0.2, 8.62), (-0.48, -0.2, 8.62), (-0.48, -0.2, -0.401766), (1.098234, -0.2, -1.98),
        (6.32, -0.2, -1.98), (6.32, -0.2, -8.62), (-2.098234, -0.2, -8.62), (-6.32, -0.2, -4.398234),
        (-6.32, 0.2, 8.62), (-0.48, 0.2, 8.62), (-0.48, 0.2, -0.401766), (1.098234, 0.2, -1.98),
        (6.32, 0.2, -1.98), (6.32, 0.2, -8.62), (-2.098234, 0.2, -8.62), (-6.32, 0.2, -4.398234),
    ], [
        1, 0, 2, 15, 8, 10, 1, 8, 0, 2, 9, 1, 3, 10, 2, 4, 11, 3, 5, 12, 4, 6, 13, 5, 7, 14, 6,
        0, 15, 7, 0, 7, 2, 7, 6, 3, 2, 7, 3, 6, 5, 3, 5, 4, 3, 9, 10, 8, 10, 11, 15, 15, 11, 14,
        11, 12, 13, 14, 11, 13, 1, 9, 8, 2, 10, 9, 3, 11, 10, 4, 12, 11, 5, 13, 12, 6, 14, 13, 7, 15, 14,
        0, 8, 15,
    ]),
    ('panel', 'rooftop_limestone_step', 'PenthouseLimestone', (0.4, -0.2, 0.9), None, [
        (-6.02, -0.16, 8.32), (-0.78, -0.16, 8.32), (-0.78, -0.16, -0.52603), (0.97397, -0.16, -2.28),
        (6.02, -0.16, -2.28), (6.02, -0.16, -8.32), (-1.97397, -0.16, -8.32), (-6.02, -0.16, -4.27397),
        (-6.02, 0.16, 8.32), (-0.78, 0.16, 8.32), (-0.78, 0.16, -0.52603), (0.97397, 0.16, -2.28),
        (6.02, 0.16, -2.28), (6.02, 0.16, -8.32), (-1.97397, 0.16, -8.32), (-6.02, 0.16, -4.27397),
    ], [
        1, 0, 2, 15, 8, 10, 1, 8, 0, 2, 9, 1, 3, 10, 2, 4, 11, 3, 5, 12, 4, 6, 13, 5, 7, 14, 6,
        0, 15, 7, 0, 7, 2, 7, 6, 3, 2, 7, 3, 6, 5, 3, 5, 4, 3, 9, 10, 8, 10, 11, 15, 15, 11, 14,
        11, 12, 13, 14, 11, 13, 1, 9, 8, 2, 10, 9, 3, 11, 10, 4, 12, 11, 5, 13, 12, 6, 14, 13, 7, 15, 14,
        0, 8, 15,
    ]),
    ('block', 'tee_bench_leg_0', 'ArtDecoBronze', (-3.88, 0.17, 9.22), None, (0.08, 0.44, 0.44), 0),
    ('block', 'tee_bench_leg_1', 'ArtDecoBronze', (-2.52, 0.17, 9.22), None, (0.08, 0.44, 0.44), 0),
    ('block', 'tee_bench_slat_0', 'OiledDarkWalnut', (-3.2, 0.4, 9.08), None, (1.72, 0.054, 0.11), 0.008),
    ('block', 'tee_bench_slat_1', 'OiledDarkWalnut', (-3.2, 0.4, 9.22), None, (1.72, 0.054, 0.11), 0.008),
    ('block', 'tee_bench_slat_2', 'OiledDarkWalnut', (-3.2, 0.4, 9.36), None, (1.72, 0.054, 0.11), 0.008),
]


def details(hole):
    """A brass sunrise, fluted lanterns and ribbed jewel canopy on the penthouse."""
    angle=-pi/4
    def wall(u,v,h):
        return (-3.484+(u+v)/sqrt(2),-5.284+(v-u)/sqrt(2),h)
    def panel(mat,u,v,bottom,top,width,depth,cut=0):
        x,z,_=wall(u,v,0)
        s.box(mat,x,z,bottom,top,width,depth,angle,cut)

    # An enamel sunburst faces both the terrace and the city skyline.
    for side in (-1,1):
        for i in range(9):
            u=(i-4)*.17
            top=4.65-.154*abs(i-4)
            panel('Ink',u,side*.066,3.786,top,.182,.193,.022)
            panel('Gold',u,side*.151,3.85,top+.035,.066,.048,.008)
        # The old stepped cornice anchors the radiating metalwork.
        for k in range(17):
            a=k*pi/16
            reach=1.168+.16*(k%2)
            def point(radius,depth):
                return wall(radius*cos(a),side*depth,3.237+radius*sin(a))
            s.beam('Gold',point(.261,.344),point(reach,.344),.043,.062)
        s.rod('Bronze',wall(0,side*.104,3.261),wall(0,side*.381,3.261),.475,24)
        s.rod('Gold',wall(0,side*.369,3.261),wall(0,side*.411,3.261),.399,24)
        s.rod('Lamp',wall(0,side*.402,3.261),wall(0,side*.437,3.261),.305,24)
        for k in (-1,1):
            for i in range(5):
                u=k*(1.719+(i-2)*.144)
                h=1.66-.19*abs(i-2)
                panel('Bronze',u,side*.274,.619,h+.18,.122,.073)
                panel('Gold',u,side*.307,.673,h+.147,.048,.047)
            for j in range(3):
                span=.842-.136*j
                panel('Ink',k*1.72,side*.243,1.939+.109*j,2.047+.109*j,span,.098)
        # Brass verticals split the dark clerestory into thin panes.
        for k in range(-10,11):
            panel('Gold',k*.247,side*.304,2.348,2.967,.034,.061)
    for side in (-1,1):
        u=side*2.52
        for k in range(8):
            a=tau*k/8
            p=wall(u+.15*cos(a),.159+.15*sin(a),3.22)
            s.rod('Gold',p,(p[0],p[1],3.693),.017,5)
        # Extend the crown down to the original corner lanterns.
        panel('Gold',u,.158,3.085,3.241,.283,.279)
        for j in range(3):
            u1=side*(.91+.234*j)
            panel('Gold',u1,.041,3.101,3.81-.197*j,.095,.218)

    # Teal, fan-cut panes and brass edging on the smaller canopy above the cup.
    for k in range(4):
        z=-5.90+k
        def tile(u,v,h):
            return (5.92+u,z+v,2.747+.08*u+h)
        p=[tile(-.61,0,.046),tile(0,-.414,.046),tile(.61,0,.046),tile(0,.414,.046)]
        s.store('Turquoise',p,[(0,1,2,3)])
        for a,b in zip(p,p[1:]+p[:1]):
            s.beam('Gold',a,b,.041,.072)
        for j in range(7):
            v=(j-3)*.13
            s.box('Bronze',5.263,z+v,2.426+.046*abs(j-3),2.752,.046,.108)
            s.box('Gold',5.244,z+v,2.458+.046*abs(j-3),2.726,.026,.031)
        s.rod('Lamp',(5.214,z,2.479),(5.214,z,2.734),.054,8)
    for x,z,r in hole['bumpers']:
        s.welt('Gold',x,z,.003,r+.212,.04,24)
        s.welt('Ink',x,z,.004,r+.166,.108,24)


def main():
    out = HERE / "hole.gltf"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1]).resolve()
    s.finish(HERE, out, "~skyline-terrace-guild", 31, details, layout_data=LAYOUT)


if __name__ == "__main__":
    main()
