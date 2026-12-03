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
BRIDGE_OUTPUT = ROOT / "app" / "static" / "css" / "m3-bootstrap-bridge.css"

# JBS brand orange. The Fidelity variant is used rather than M3's default
# TonalSpot because TonalSpot desaturates the source towards a muted
# wallpaper-derived palette; Fidelity keeps the brand colour intact, landing
# it exactly on primary-container.
SOURCE = 0xEF820D

# Additional brand and semantic colours. Material 3 has no success or warning
# role, so these are "custom colours": each gets its own tonal palette and the
# standard four-role treatment.
EXTENDED = {
    # The JBS institutional palette. The Ethics app had these as raw literals
    # behind hand-written --jbs-* variables, with no tonal range and no
    # guaranteed foreground, so "white on brand" was applied by eye and
    # measured 2.67:1 on every Ethics dashboard. Generating them gives each
    # brand colour a container and an "on" colour that Material 3 vouches for.
    # Note: the Ethics CSS called #022169 "teal". It is navy; the real teal
    # is #00b6b5 and had no variable at all.
    "jbs-navy": 0x022169,
    "jbs-teal": 0x00B6B5,
    "jbs-purple": 0x4F2365,
    "jbs-yellow": 0xFFCB05,
    "jbs-crimson": 0xCE0F46,
    "jbs-grey": 0x939598,
    "success": 0x16A34A,
    "warning": 0xD97706,
    # The KPI and quick-action cards colour-code by category. Material 3 has
    # no violet role, and a categorical set needs hues that stay apart, so
    # this is generated centrally rather than left as a literal in app.css.
    "violet": 0x7E22CE,
    # "info" is generated here rather than taken from the tertiary role.
    # Under SchemeFidelity, tertiary-container stays close to the source and
    # came out as #00a7fa -- a saturated blue that reads as a button, not as
    # the pale status tint the pills need. The custom-colour path gives the
    # tone-90 container that success, warning and error already use.
    "info": 0x2563EB,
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

# Verified against Google's own token source, material-web
# tokens/versions/v0_192/_md-sys-state.scss. Focus and pressed are 0.12, not
# the 0.10 this file carried before.
STATE_LAYERS = [("hover", "0.08"), ("focus", "0.12"), ("pressed", "0.12"), ("dragged", "0.16")]

# Material 3 lays out on a 4dp grid. Named steps so spacing is a decision with
# a name rather than a number someone typed.
SPACING = [
    ("0", "0px"), ("1", "4px"), ("2", "8px"), ("3", "12px"), ("4", "16px"),
    ("5", "20px"), ("6", "24px"), ("7", "28px"), ("8", "32px"), ("9", "36px"),
    ("10", "40px"), ("12", "48px"), ("14", "56px"), ("16", "64px"),
    ("20", "80px"), ("24", "96px"),
]

# Window size classes. These replace the eleven ad hoc breakpoints the two apps
# had accumulated, of which only 600 coincided with the spec by accident.
WINDOW_CLASSES = [
    ("compact-max", "599px"),
    ("medium-min", "600px"), ("medium-max", "839px"),
    ("expanded-min", "840px"), ("expanded-max", "1199px"),
    ("large-min", "1200px"), ("large-max", "1599px"),
    ("extra-large-min", "1600px"),
]

# Pane margins per window size class, and the navigation component M3 specifies
# at that width.
WINDOW_MARGINS = [("compact", "16px"), ("medium", "24px"), ("expanded", "24px"),
                  ("large", "24px"), ("extra-large", "24px")]

# Component sizes, from material-web tokens/versions/v0_192/_md-comp-*.scss.
# The touch target is separate from the container: Material 3 draws a 40dp
# button but still requires 48dp of hit area, which is an ::after on the web.
COMPONENT_SIZES = [
    ("button-height", "40px"),
    ("button-touch-target", "48px"),
    ("icon-button-size", "40px"),
    ("text-field-height", "56px"),
    ("tab-height", "48px"),
    ("tab-indicator-height", "3px"),
    ("chip-height", "32px"),
    ("list-item-one-line", "56px"),
    ("list-item-two-line", "72px"),
    ("list-item-three-line", "88px"),
    ("list-item-space", "16px"),
    ("top-app-bar-height", "64px"),
    ("navigation-rail-width", "80px"),
    ("navigation-bar-height", "80px"),
]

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


# Status tints are read as a set -- a green pill sits beside a blue one -- so
# they have to carry comparable chroma or the loudest hue dominates. Taking the
# container straight off the source palette does not give that: at tone 90 the
# hues hold wildly different chroma, and #16A34A came out at 64 against 13-22
# for every other status colour, a mint that shouted next to pale peach and
# lilac. Capping the container (and only the container -- the tone-40 ink stays
# at full strength) brings the family into line. 24 is just above the highest
# chroma the other hues reach on their own, so only green is pulled back.
CONTAINER_CHROMA_CAP = 24.0


def _container(argb, tone):
    """The container tone of a custom colour, with its chroma capped."""
    source = Hct.from_int(argb)
    chroma = min(source.chroma, CONTAINER_CHROMA_CAP)
    return Hct.from_hct(source.hue, chroma, tone).to_int()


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
        out.append((f"{name}-container", hex_of(_container(argb, tones["-container"]))))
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



def _rgb_triple(hex_value):
    h = hex_value.lstrip("#")
    return ", ".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def write_bootstrap_bridge():
    """Map Bootstrap 5.3's CSS variables onto the Material 3 palette.

    The Ethics app uses 1,589 Bootstrap classes across 83 templates, so this
    is how Material 3 reaches it without editing their markup.

    Bootstrap 5.3 is only partly variable-driven, which decides the shape of
    this file. Tables, forms, cards and links chain to global variables
    (`--bs-body-bg`, `--bs-border-color`, …), so overriding those at :root
    reaches them. Buttons, alerts and badges compile their colours as
    literals (`.btn-primary{--bs-btn-bg:#0d6efd}`), so each variant has to be
    overridden on its own selector. Overriding `--bs-primary` alone does
    nothing to a button -- verified against bootstrap@5.3.3.
    """
    scheme = SchemeFidelity(Hct.from_int(SOURCE), False, 0.0)
    c = {name: hex_of(role_attr(name).get_argb(scheme)) for name in CORE_ROLES}
    ext = dict(extended_colours(False))

    # Keep Ethics consistent with the MBA app's brand-fill decision: filled
    # actions carry the brand orange with a dark foreground, not white.
    fill, on_fill = c["primary-container"], c["on-primary-container"]

    def button(selector, bg, fg, hover_bg):
        return f"""{selector} {{
  --bs-btn-bg: {bg};
  --bs-btn-color: {fg};
  --bs-btn-border-color: {bg};
  --bs-btn-hover-bg: {hover_bg};
  --bs-btn-hover-color: {fg};
  --bs-btn-hover-border-color: {hover_bg};
  --bs-btn-active-bg: {hover_bg};
  --bs-btn-active-color: {fg};
  --bs-btn-active-border-color: {hover_bg};
  --bs-btn-disabled-bg: {bg};
  --bs-btn-disabled-color: {fg};
  --bs-btn-disabled-border-color: {bg};
}}"""

    parts = [
        "/* GENERATED FILE - do not edit by hand.",
        " *",
        " * Regenerate with:  python scripts/generate_m3_tokens.py",
        " *",
        " * Bridges Bootstrap 5.3 onto the Material 3 palette so the Ethics app",
        " * picks up Material 3 without its 105 standalone templates being",
        " * rewritten. Load it AFTER bootstrap.min.css and after m3-tokens.css.",
        " *",
        " * Bootstrap 5.3 is only partly variable-driven. Tables, forms, cards and",
        " * links chain to the global --bs-* variables below. Buttons, alerts and",
        " * badges compile literals per variant, so they are overridden by",
        " * selector further down; overriding --bs-primary alone does nothing to",
        " * a button.",
        " */",
        "",
        ":root {",
        "  /* Global variables: these reach tables, forms, cards and links. */",
        f"  --bs-primary: {c['primary']};",
        f"  --bs-primary-rgb: {_rgb_triple(c['primary'])};",
        f"  --bs-body-bg: {c['surface']};",
        f"  --bs-body-bg-rgb: {_rgb_triple(c['surface'])};",
        f"  --bs-body-color: {c['on-surface']};",
        f"  --bs-body-color-rgb: {_rgb_triple(c['on-surface'])};",
        f"  --bs-emphasis-color: {c['on-surface']};",
        f"  --bs-secondary-color: {c['on-surface-variant']};",
        f"  --bs-secondary-bg: {c['surface-container-low']};",
        f"  --bs-tertiary-color: {c['on-surface-variant']};",
        f"  --bs-tertiary-bg: {c['surface-container']};",
        f"  --bs-border-color: {c['outline-variant']};",
        f"  --bs-border-color-translucent: {c['outline-variant']};",
        f"  --bs-link-color: {c['primary']};",
        f"  --bs-link-color-rgb: {_rgb_triple(c['primary'])};",
        f"  --bs-link-hover-color: {c['on-primary-container']};",
        f"  --bs-danger: {c['error']};",
        f"  --bs-danger-rgb: {_rgb_triple(c['error'])};",
        f"  --bs-success: {ext['success']};",
        f"  --bs-success-rgb: {_rgb_triple(ext['success'])};",
        f"  --bs-warning: {ext['warning']};",
        f"  --bs-warning-rgb: {_rgb_triple(ext['warning'])};",
        "",
        "  /* Material 3 shape scale. */",
        "  --bs-border-radius: 8px;",
        "  --bs-border-radius-sm: 4px;",
        "  --bs-border-radius-lg: 12px;",
        "  --bs-border-radius-xl: 16px;",
        "  --bs-border-radius-2xl: 28px;",
        "  --bs-border-radius-pill: 9999px;",
        "}",
        "",
        "/* Buttons: compiled as literals upstream, so overridden per variant. */",
        button(".btn-primary", fill, on_fill, c["on-primary-container"]),
        "",
        button(".btn-secondary", c["secondary-container"], c["on-secondary-container"], c["on-secondary-container"]),
        "",
        button(".btn-success", ext["success-container"], ext["on-success-container"], ext["on-success-container"]),
        "",
        button(".btn-danger", c["error-container"], c["on-error-container"], c["on-error-container"]),
        "",
        button(".btn-warning", ext["warning-container"], ext["on-warning-container"], ext["on-warning-container"]),
        "",
        button(".btn-info", c["tertiary-container"], c["on-tertiary-container"], c["on-tertiary-container"]),
        "",
        f""".btn-outline-primary {{
  --bs-btn-color: {c['primary']};
  --bs-btn-border-color: {c['outline']};
  --bs-btn-hover-bg: {fill};
  --bs-btn-hover-color: {on_fill};
  --bs-btn-hover-border-color: {fill};
  --bs-btn-active-bg: {fill};
  --bs-btn-active-color: {on_fill};
}}""",
        "",
        "/* Shape and size. Material 3 draws a filled button at 40dp on a full",
        "   corner, and meets the 48dp touch target with an overlay rather than",
        "   by growing the control -- the two are separate requirements. This",
        "   file previously set the container itself to 48dp, which is the hit",
        "   area, not the button. */",
        ".btn {",
        "  position: relative;",
        "  min-height: 40px;",
        "  border-radius: 9999px;",
        "}",
        "",
        ".btn::after {",
        "  content: \"\";",
        "  position: absolute;",
        "  inset: 50% 0 auto 0;",
        "  translate: 0 -50%;",
        "  height: 48px;",
        "  min-height: 100%;",
        "}",
        "",
        ".btn-sm {",
        "  /* A dense button is still drawn small; the overlay above keeps it",
        "     tappable. */",
        "  min-height: 32px;",
        "}",
        "",
        "/* Contextual surfaces. */",
        f""".alert-success {{
  --bs-alert-bg: {ext['success-container']};
  --bs-alert-color: {ext['on-success-container']};
  --bs-alert-border-color: {ext['success']};
}}

.alert-danger {{
  --bs-alert-bg: {c['error-container']};
  --bs-alert-color: {c['on-error-container']};
  --bs-alert-border-color: {c['error']};
}}

.alert-warning {{
  --bs-alert-bg: {ext['warning-container']};
  --bs-alert-color: {ext['on-warning-container']};
  --bs-alert-border-color: {ext['warning']};
}}

.alert-info {{
  --bs-alert-bg: {c['tertiary-container']};
  --bs-alert-color: {c['on-tertiary-container']};
  --bs-alert-border-color: {c['tertiary']};
}}""",
        "",
    ]
    BRIDGE_OUTPUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"Wrote {BRIDGE_OUTPUT.relative_to(ROOT)}")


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
    parts.append("  /* Spacing scale (4dp grid) */")
    for name, value in SPACING:
        parts.append(f"  --md-sys-spacing-{name}: {value};")
    parts.append("")
    parts.append("  /* Window size class breakpoints */")
    for name, value in WINDOW_CLASSES:
        parts.append(f"  --md-sys-window-{name}: {value};")
    parts.append("")
    parts.append("  /* Pane margin per window size class */")
    for name, value in WINDOW_MARGINS:
        parts.append(f"  --md-sys-window-{name}-margin: {value};")
    parts.append("")
    parts.append("  /* Component sizes */")
    for name, value in COMPONENT_SIZES:
        parts.append(f"  --md-comp-{name}: {value};")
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
    write_bootstrap_bridge()


if __name__ == "__main__":
    main()
