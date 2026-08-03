"""
CLI for the multi-client design generator.

Every template registered in templates/ (see templates/registry.py) gets a
subcommand automatically — one argparse flag per declared Param. Add a new
template by creating templates/<name>.py and it shows up here with no
changes to this file.

Examples:
    python generate.py --client growth-academy myth-bust \\
        --photo-path clients/growth-academy/assets/photos/chris_solo.jpg \\
        --setup-lines "YOUR WEBSITE" "IS A" --struck-word BROCHURE \\
        --correction-lines "SALES" "TOOL" \\
        --attribution "Chris Lapa, NDIS Marketing Consultant" \\
        --out clients/growth-academy/outputs/myth_bust_new.jpg

    python generate.py --client growth-academy thumbnail \\
        --photo-path clients/growth-academy/assets/photos/chris_solo.jpg \\
        --tag-text "AI FOR NDIS BUSINESS" \\
        --headline-lines "HOW AI FINDS" "YOUR NEXT" "CONTENT IDEA" \\
        --subtext "in less than 5 minutes a day" \\
        --out clients/growth-academy/outputs/thumbnail_new.jpg

Run `python generate.py --help` or `python generate.py <template> --help` for all options.
"""

import argparse
import json

from design_system import Brand
import templates as t


def _add_param_argument(parser, param):
    flag = "--" + param.name.replace("_", "-")
    if param.kind == "lines":
        parser.add_argument(flag, nargs="+", required=param.required, default=param.default, help=param.help)
    elif param.kind == "bool":
        parser.add_argument(flag, action=argparse.BooleanOptionalAction, default=param.default, help=param.help)
    elif param.kind == "json":
        parser.add_argument(flag, type=json.loads, required=param.required, default=param.default, help=param.help)
    else:  # text, textarea, color, photo
        parser.add_argument(flag, required=param.required, default=param.default, help=param.help)


def main():
    parser = argparse.ArgumentParser(description="Multi-client on-brand design generator")
    parser.add_argument("--client", required=True, help="Client slug, e.g. growth-academy")
    sub = parser.add_subparsers(dest="command", required=True)

    specs = t.all_templates()
    for spec in specs.values():
        p = sub.add_parser(spec.key, help=spec.description or spec.label)
        p.add_argument("--out", required=True, help="Output image path")
        if spec.svg_func:
            p.add_argument("--format", choices=["jpg", "svg"], default="jpg",
                            help="Output format (svg is vector, importable into Figma)")
        for param in spec.params:
            _add_param_argument(p, param)

    args = parser.parse_args()
    spec = specs[args.command]
    brand = Brand.load(args.client)

    use_svg = spec.svg_func and getattr(args, "format", "jpg") == "svg"
    func = spec.svg_func if use_svg else spec.func

    kwargs = {param.name: getattr(args, param.name) for param in spec.params}
    out_path = func(brand=brand, out_path=args.out, **kwargs)

    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
