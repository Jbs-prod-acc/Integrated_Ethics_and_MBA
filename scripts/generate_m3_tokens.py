"""Generate app/static/css/m3-tokens.css from the JBS brand colours.

Material 3's guarantees come from generating tonal palettes in the HCT colour
space, not from picking tints by eye, so this uses Google's own algorithm via
`materialyoucolor` (a port of material-color-utilities). Committing the
generator rather than only its output means the palette is reproducible and
reviewable when the brand colours change.

    python scripts/generate_m3_tokens.py

Stage 1 of docs/MATERIAL3_MIGRATION_PLAN.md. Nothing consumes these tokens
yet; Stage 2 aliases the existing tokens onto them.
"""

from pathlib import Path

from materialyoucolor.dynamiccolor.material_dynamic_colors import MaterialDynamicColors as Roles
from materialyoucolor.hct import Hct
from materialyoucolor.palettes.tonal_palette import TonalPalette
from materialyoucolor.scheme.scheme_fidelity import SchemeFidelity


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "app" / "static" / "css" / "m3-tokens.css"

# JBS brand orange. The Fidelity variant is used rather than M3's default
# TonalSpot because TonalSpot desaturates the source towards a muted
# wallpaper-derived palette; Fidelity keeps the brand colour intact, landing
# it exactly on primary-container.
SOURCE = 0xEF820D

# Additional brand and semantic colours. Material 3 has no success or warning
# role, so these are "custom colours": each gets its own tonal palette and the
# standard four-role treatment.
EXTENDED = {
    "jbs-navy": 0x022169,   # brand secondary, used across JBS material
    "success": 0x16A34A,
    "warning": 0xD97706,
}

# Role name in CSS -> attribute on MaterialDynamicColors.
CORE_ROLES = [
    "primary", "on-primary", "primary-container", "on-primary-container",
    "secondary", "on-secondary", "secondary-container", "on-secondary-container",
    "tertiary", "on-tertiary", "tertiary-container", "on-tertiary-container",
    "error", "on-error", "error-container", "on-error-container",
    "background", "on-background",
    "surface", "on-surface", "surface-variant", "on-surface-variant",
    "surface-dim", "surface-bright",
    "surface-container-lowest", "surface-container-low", "surface-container",
    "surface-container-high", "surface-container-highest",
    "inverse-surface", "inverse-on-surface", "inverse-primary",
    "outline", "outline-variant",
    "shadow", "scrim", "surface-tint",
    "primary-fixed", "primary-fixed-dim", "on-primary-fixed", "on-primary-fixed-variant",
    "secondary-fixed", "secondary-fixed-dim", "on-secondary-fixed", "on-secondary-fixed-variant",
    "tertiary-fixed", "tertiary-fixed-dim", "on-tertiary-fixed", "on-tertiary-fixed-variant",
]

# Material 3 type scale: (role, size px, line-height px, weight, tracking em).
TYPE_SCALE = [
    ("display-large", 57, 64, 400, "-0.25px"),
    ("display-medium", 45, 52, 400, "0px"),
    ("display-small", 36, 44, 400, "0px"),
    ("headline-large", 32, 40, 400, "0px"),
    ("headline-medium", 28, 36, 400, "0px"),
    ("headline-small", 24, 32, 400, "0px"),
    ("title-large", 22, 28, 400, "0px"),
    ("title-medium", 16, 24, 500, "0.15px"),
    ("title-small", 14, 20, 500, "0.1px"),
    ("body-large", 16, 24, 400, "0.5px"),
    ("body-medium", 14, 20, 400, "0.25px"),
    ("body-small", 12, 16, 400, "0.4px"),
    ("label-large", 14, 20, 500, "0.1px"),
    ("label-medium", 12, 16, 500, "0.5px"),
    ("label-small", 11, 16, 500, "0.5px"),
]

SHAPE = [
    ("none", "0px"), ("extra-small", "4px"), ("small", "8px"),
    ("medium", "12px"), ("large", "16px"), ("extra-large", "28px"),
    ("full", "9999px"),
]

ELEVATION = [
    ("level0", "none"),
    ("level1", "0 1px 2px rgba(0, 0, 0, 0.30), 0 1px 3px 1px rgba(0, 0, 0, 0.15)"),
    ("level2", "0 1px 2px rgba(0, 0, 0, 0.30), 0 2px 6px 2px rgba(0, 0, 0, 0.15)"),
    ("level3", "0 1px 3px rgba(0, 0, 0, 0.30), 0 4px 8px 3px rgba(0, 0, 0, 0.15)"),
    ("level4", "0 2px 3px rgba(0, 0, 0, 0.30), 0 6px 10px 4px rgba(0, 0, 0, 0.15)"),
    ("level5", "0 4px 4px rgba(0, 0, 0, 0.30), 0 8px 12px 6px rgba(0, 0, 0, 0.15)"),
]

STATE_LAYERS = [("hover", "0.08"), ("focus", "0.10"), ("pressed", "0.10"), ("dragged", "0.16")]

EASING = [
    ("emphasized", "cubic-bezier(0.2, 0, 0, 1)"),
    ("emphasized-decelerate", "cubic-bezier(0.05, 0.7, 0.1, 1)"),
    ("emphasized-accelerate", "cubic-bezier(0.3, 0, 0.8, 0.15)"),
    ("standard", "cubic-bezier(0.2, 0, 0, 1)"),
    ("standard-decelerate", "cubic-bezier(0, 0, 0, 1)"),
    ("standard-accelerate", "cubic-bezier(0.3, 0, 1, 1)"),
    ("linear", "cubic-bezier(0, 0, 1, 1)"),
]

DURATION = [
    ("short1", "50ms"), ("short2", "100ms"), ("short3", "150ms"), ("short4", "200ms"),
    ("medium1", "250ms"), ("medium2", "300ms"), ("medium3", "350ms"), ("medium4", "400ms"),
    ("long1", "450ms"), ("long2", "500ms"), ("long3", "550ms"), ("long4", "600ms"),
]

def hex_of(argb):
    return "#%06x" % (argb & 0xFFFFFF)


def role_attr(css_name):
    attr = css_name.replace("-", "_")
    if not hasattr(Roles, attr):
        raise KeyError(f"MaterialDynamicColors has no role '{attr}' (for --md-sys-color-{css_name})")
    return getattr(Roles, attr)


def core_colours(dark):
    scheme = SchemeFidelity(Hct.from_int(SOURCE), dark, 0.0)
    return [(name, hex_of(role_attr(name).get_argb(scheme))) for name in CORE_ROLES]


def extended_colours(dark):
    """Four roles per custom colour, per the Material 3 custom-colour spec."""
    out = []
    for name, argb in EXTENDED.items():
        palette = TonalPalette.from_int(argb)
        tones = (
            {"": 80, "on-": 20, "-container": 30, "on--container": 90}
            if dark else
            {"": 40, "on-": 100, "-container": 90, "on--container": 10}
        )
        out.append((f"{name}", hex_of(palette.tone(tones[""]))))
        out.append((f"on-{name}", hex_of(palette.tone(tones["on-"]))))
        out.append((f"{name}-container", hex_of(palette.tone(tones["-container"]))))
        out.append((f"on-{name}-container", hex_of(palette.tone(tones["on--container"]))))
    return out


def render_colour_block(selector, dark, note):
    lines = [f"{selector} {{", f"  /* {note} */"]
    for name, value in core_colours(dark):
        lines.append(f"  --md-sys-color-{name}: {value};")
    lines.append("")
    lines.append("  /* Custom colours: Material 3 defines no success or warning role. */")
    for name, value in extended_colours(dark):
        lines.append(f"  --md-extended-color-{name}: {value};")
    lines.append("}")
    return "\n".join(lines)


def main():
    src = Hct.from_int(SOURCE)
    parts = [
        "/* GENERATED FILE - do not edit by hand.",
        " *",
        " * Regenerate with:  python scripts/generate_m3_tokens.py",
        " *",
        f" * Source colour: {hex_of(SOURCE)} (JBS orange)",
        f" *   HCT hue {src.hue:.1f}, chroma {src.chroma:.1f}, tone {src.tone:.1f}",
        " * Scheme variant: Fidelity -- preserves the brand colour, which lands on",
        " *   primary-container. Material 3's default TonalSpot variant would",
        " *   desaturate it towards a muted wallpaper palette.",
        " *",
        " * Note that the brand orange is NOT --md-sys-color-primary in light mode:",
        " * primary must carry 4.5:1 against on-primary, and the brand orange on",
        " * white measures 2.67:1. Material 3 resolves this by placing the brand",
        " * colour on primary-container, paired with a dark on-primary-container.",
        " */",
        "",
        render_colour_block(":root", False, "Light scheme (active)"),
        "",
        "/* Dark scheme: authored, deliberately inert.",
        " * Nothing sets data-bs-theme yet. Stage 5 of the migration plan wires it",
        " * up; defining it now means the colour decisions were made once. The",
        " * attribute matches Bootstrap 5.3's own theming hook so the two agree. */",
        render_colour_block('[data-bs-theme="dark"]', True, "Dark scheme (not yet enabled)"),
        "",
        ":root {",
        "  /* Typefaces. Material 3 specifies Roboto; these are indirections so the",
        "     family can be changed centrally if brand guidelines require it. */",
        '  --md-ref-typeface-brand: Roboto, "Helvetica Neue", Arial, sans-serif;',
        '  --md-ref-typeface-plain: Roboto, "Helvetica Neue", Arial, sans-serif;',
        "",
        "  /* Type scale */",
    ]
    for role, size, line_height, weight, tracking in TYPE_SCALE:
        family = "brand" if role.startswith(("display", "headline")) else "plain"
        parts.append(f"  --md-sys-typescale-{role}-font: var(--md-ref-typeface-{family});")
        parts.append(f"  --md-sys-typescale-{role}-size: {size}px;")
        parts.append(f"  --md-sys-typescale-{role}-line-height: {line_height}px;")
        parts.append(f"  --md-sys-typescale-{role}-weight: {weight};")
        parts.append(f"  --md-sys-typescale-{role}-tracking: {tracking};")
    parts.append("")
    parts.append("  /* Shape scale */")
    for name, value in SHAPE:
        parts.append(f"  --md-sys-shape-corner-{name}: {value};")
    parts.append("")
    parts.append("  /* Elevation */")
    for name, value in ELEVATION:
        parts.append(f"  --md-sys-elevation-{name}: {value};")
    parts.append("")
    parts.append("  /* State layer opacities */")
    for name, value in STATE_LAYERS:
        parts.append(f"  --md-sys-state-{name}-state-layer-opacity: {value};")
    parts.append("")
    parts.append("  /* Motion */")
    for name, value in EASING:
        parts.append(f"  --md-sys-motion-easing-{name}: {value};")
    for name, value in DURATION:
        parts.append(f"  --md-sys-motion-duration-{name}: {value};")
    parts.append("}")
    parts.append("")

    OUTPUT.write_text("\n".join(parts), encoding="utf-8")
    token_count = sum(1 for line in OUTPUT.read_text(encoding="utf-8").splitlines()
                      if line.strip().startswith("--"))
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({token_count} tokens)")


if __name__ == "__main__":
    main()
