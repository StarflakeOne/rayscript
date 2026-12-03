"""Ready-made textures named after POV-Ray's textures.inc.

They are RayScript's own versions, made to look like their namesakes in
Cycles, so scenes that use these names look as intended.
"""

from .colors_inc import COLORS as C
from .materials import finish, glass, interior, material, metal, texture
from .patterns import agate, bozo, granite, marble, wood


def _wood(light, dark, rings_scale=0.15):
    """Wood rings; colours are given in sRGB-like values and made linear here."""
    light = tuple(c ** 2.2 for c in light)
    dark = tuple(c ** 2.2 for c in dark)
    return texture(wood([(0.0, light), (0.55, light), (0.8, dark), (1.0, light)],
                        turbulence=0.08, octaves=4, scale=rings_scale),
                   finish=finish(roughness=0.35, specular=0.4, coat=0.2), name="wood")


def _marble(base, vein, turbulence=0.9):
    return texture(marble([(0.0, base), (0.8, base), (0.95, vein), (1.0, vein)],
                          turbulence=turbulence),
                   finish=finish(roughness=0.15, coat=0.3), name="marble")


TEXTURES = {
    # Metals
    "Aluminum": metal("aluminium", roughness=0.2, name="Aluminum"),
    "Brass_Metal": metal("brass", roughness=0.18, name="Brass_Metal"),
    "Bronze_Metal": metal((0.62, 0.42, 0.22), roughness=0.22, name="Bronze_Metal"),
    "Brushed_Aluminum": metal("aluminium", roughness=0.35, name="Brushed_Aluminum"),
    "Chrome_Metal": metal("chrome", roughness=0.05, name="Chrome_Metal"),
    "Copper_Metal": metal("copper", roughness=0.15, name="Copper_Metal"),
    "Gold_Metal": metal("gold", roughness=0.12, name="Gold_Metal"),
    "Polished_Chrome": metal("chrome", roughness=0.01, name="Polished_Chrome"),
    "Silver_Metal": metal("silver", roughness=0.12, name="Silver_Metal"),

    # Glass and water
    "Glass": glass(name="Glass"),
    "Glass2": glass(ior=1.5, roughness=0.02, name="Glass2"),
    "Glass3": glass((0.98, 1.0, 0.98), ior=1.5, fade_distance=2.0,
                    fade_color=(0.6, 0.9, 0.7), name="Glass3"),
    "Green_Glass": glass((0.6, 1.0, 0.7), fade_distance=1.0, fade_color=(0.2, 0.7, 0.3),
                         name="Green_Glass"),
    "Ruby_Glass": glass((1.0, 0.5, 0.5), fade_distance=0.6, fade_color=(0.7, 0.05, 0.1),
                        name="Ruby_Glass"),
    "Water": texture((0.85, 0.95, 1.0), filter=1.0,
                     interior=interior(ior=1.33, fade_distance=4.0, fade_color=(0.2, 0.5, 0.6)),
                     finish=finish(roughness=0.02), name="Water"),

    # Stone
    "Blood_Marble": _marble((0.08, 0.0, 0.0), (0.7, 0.05, 0.05)),
    "Jade": texture(marble([(0.0, (0.1, 0.5, 0.25)), (0.6, (0.05, 0.35, 0.15)),
                            (1.0, (0.3, 0.7, 0.45))], turbulence=1.5),
                    finish=finish(roughness=0.1, subsurface=0.4, subsurface_radius=0.05),
                    name="Jade"),
    "Pink_Granite": texture(granite([(0.0, (0.9, 0.7, 0.7)), (0.5, (0.65, 0.45, 0.45)),
                                     (0.8, (0.25, 0.2, 0.2)), (1.0, (0.95, 0.9, 0.9))]),
                            finish=finish(roughness=0.3), name="Pink_Granite"),
    "Red_Marble": _marble((0.85, 0.4, 0.35), (0.35, 0.05, 0.05)),
    "White_Marble": _marble((0.95, 0.95, 0.93), (0.45, 0.45, 0.5)),
    "Brown_Agate": texture(agate([(0.0, (0.55, 0.3, 0.12)), (0.5, (0.85, 0.6, 0.35)),
                                  (1.0, (0.35, 0.15, 0.05))]),
                           finish=finish(roughness=0.15, coat=0.4), name="Brown_Agate"),
    "Sapphire_Agate": texture(agate([(0.0, (0.05, 0.1, 0.5)), (0.5, (0.3, 0.45, 0.9)),
                                     (1.0, (0.02, 0.05, 0.25))]),
                              finish=finish(roughness=0.1, coat=0.5), name="Sapphire_Agate"),

    # Wood
    "Cherry_Wood": _wood((0.67, 0.3, 0.18), (0.4, 0.13, 0.07)),
    "Dark_Wood": _wood((0.3, 0.18, 0.1), (0.15, 0.08, 0.04)),
    "Pine_Wood": _wood((0.88, 0.7, 0.45), (0.6, 0.4, 0.2)),
    "Tan_Wood": _wood((0.8, 0.6, 0.4), (0.55, 0.38, 0.22)),

    # Other
    "Candy_Cane": texture(marble([(0.0, C["White"]), (0.5, C["White"]), (0.5, C["Red"]),
                                  (1.0, C["Red"])], scale=0.3), finish=finish(roughness=0.2,
                                                                             coat=0.6),
                          name="Candy_Cane"),
    "Cloud_Sky": texture(bozo([(0.0, (0.2, 0.35, 0.8)), (0.5, (0.35, 0.5, 0.9)),
                               (0.75, (1.0, 1.0, 1.0)), (1.0, (0.85, 0.85, 0.9))],
                              turbulence=0.6, scale=(1.0, 0.3, 1.0)),
                         finish=finish(ambient=1.0, diffuse=0.0), name="Cloud_Sky"),
    "Mirror": metal((0.95, 0.95, 0.95), roughness=0.0, name="Mirror"),
    "Rubber": material((0.08, 0.08, 0.08), roughness=0.8, name="Rubber"),
}
