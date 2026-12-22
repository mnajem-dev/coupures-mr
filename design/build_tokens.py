"""Génère les tokens pour le mobile et le web à partir de design/tokens.json.

Usage : python design/build_tokens.py
Ne modifiez jamais tokens.ts ni tokens.css à la main : changez tokens.json, puis relancez ce script.
La CI vérifie que les fichiers générés sont à jour.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
HEADER = "Généré par design/build_tokens.py à partir de design/tokens.json. Ne pas modifier à la main."


def camel(name):
    head, *rest = name.split("-")
    return head + "".join(p.capitalize() for p in rest)


def px(value):
    return int(value.removesuffix("px"))


def main():
    t = json.loads((HERE / "tokens.json").read_text(encoding="utf-8"))
    themes = [th["id"] for th in t["color"]["themes"]]
    colors = t["color"]["tokens"]

    # --- React Native (Expo) : des nombres, pas d'unités ---
    lines = [f"// {HEADER}", ""]
    for th in themes:
        lines.append(f"export const {th}Colors = {{")
        for c in colors:
            lines.append(f"  {camel(c['name'])}: '{c['value'][th]}',")
        lines.append("} as const;")
        lines.append("")
    lines.append("export const spacing = {")
    for s in t["spacing"]["tokens"]:
        lines.append(f"  {camel(s['name'])}: {px(s['value'])},")
    lines.append("} as const;")
    lines.append("")
    lines.append("export const radius = {")
    for r in t["radius"]["tokens"]:
        lines.append(f"  {camel(r['name'])}: {px(r['value'])},")
    lines.append("} as const;")
    lines.append("")
    lines.append("// Police : @expo-google-fonts/ibm-plex-sans-arabic (400, 600, 700)")
    lines.append("export const typography = {")
    for st in t["type"]["groups"][0]["styles"]:
        lines.append(
            f"  {camel(st['name'])}: {{ fontSize: {px(st['fontSize'])}, lineHeight: {px(st['lineHeight'])}, "
            f"fontWeight: '{st['fontWeight']}' }},"
        )
    lines.append("} as const;")
    lines.append("")
    lines.append("export type ColorName = keyof typeof lightColors;")
    (HERE / "tokens.ts").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # --- Web (React) : variables CSS, thème clair par défaut, sombre avec data-theme ---
    css = [f"/* {HEADER} */", "", ":root,", f'[data-theme="{themes[0]}"] {{']
    css += [f"  --{c['name']}: {c['value'][themes[0]]};" for c in colors]
    css += [f"  --{s['name']}: {s['value'][themes[0]]};" for s in t.get("shadow", {}).get("tokens", [])]
    css.append("}")
    for th in themes[1:]:
        css.append(f'[data-theme="{th}"] {{')
        css += [f"  --{c['name']}: {c['value'][th]};" for c in colors]
        css += [f"  --{s['name']}: {s['value'][th]};" for s in t.get("shadow", {}).get("tokens", [])]
        css.append("}")
    css.append(":root {")
    css += [f"  --{s['name']}: {s['value']};" for s in t["spacing"]["tokens"]]
    css += [f"  --{r['name']}: {r['value']};" for r in t["radius"]["tokens"]]
    css += [f"  --font-{k}: {v};" for k, v in t["type"]["families"].items()]
    css.append("}")
    for st in t["type"]["groups"][0]["styles"]:
        css.append(
            f".text-{st['name']} {{ font: {st['fontWeight']} {st['fontSize']}/{st['lineHeight']} var(--font-sans); }}"
        )
    (HERE / "tokens.css").write_text("\n".join(css) + "\n", encoding="utf-8")
    print("design/tokens.ts et design/tokens.css générés")


if __name__ == "__main__":
    main()
