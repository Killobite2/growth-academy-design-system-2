"""
CLI for The Growth Academy design system.

Examples:
    python generate.py myth-bust --photo ../assets/photos/chris_solo.jpg \\
        --setup "YOUR WEBSITE" "IS A" --struck BROCHURE --correction "SALES" "TOOL" \\
        --attribution "Chris Lapa, NDIS Marketing Consultant" \\
        --out ../examples/output/myth_bust_new.jpg

    python generate.py thumbnail --photo ../assets/photos/chris_solo.jpg \\
        --tag "AI FOR NDIS BUSINESS" \\
        --headline "HOW AI FINDS" "YOUR NEXT" "CONTENT IDEA" \\
        --subtext "in less than 5 minutes a day" \\
        --out ../examples/output/thumbnail_new.jpg

Run `python generate.py --help` or `python generate.py <command> --help` for all options.
New templates: add a function to templates.py, then wire a subcommand here.
"""

import argparse
import design_system as ds
import templates as t


def main():
    parser = argparse.ArgumentParser(description="The Growth Academy design generator")
    sub = parser.add_subparsers(dest="command", required=True)

    p1 = sub.add_parser("myth-bust", help="Vintage quote-poster myth-busting template")
    p1.add_argument("--photo", required=True)
    p1.add_argument("--setup", nargs="+", required=True, help="Setup lines, e.g. 'YOUR WEBSITE' 'IS A'")
    p1.add_argument("--struck", required=True, help="Word to strike through")
    p1.add_argument("--correction", nargs="+", required=True, help="Big correction lines")
    p1.add_argument("--attribution", required=True)
    p1.add_argument("--out", required=True)
    p1.add_argument("--color", action="store_true", help="Keep photo in color instead of grayscale")

    p2 = sub.add_parser("thumbnail", help="Podcast-style talking-head thumbnail")
    p2.add_argument("--photo", required=True)
    p2.add_argument("--tag", required=True)
    p2.add_argument("--headline", nargs="+", required=True, help="Headline lines, last one is highlighted coral")
    p2.add_argument("--subtext", required=True)
    p2.add_argument("--out", required=True)

    p3 = sub.add_parser("quote-card", help="Tweet-style quote card over an event photo")
    p3.add_argument("--photo", required=True)
    p3.add_argument("--handle", default="@chrislapagrowth")
    p3.add_argument("--quote", nargs="+", required=True, help="Quote lines in order")
    p3.add_argument("--cta", default=None)
    p3.add_argument("--out", required=True)

    args = parser.parse_args()

    if args.command == "myth-bust":
        t.myth_bust_poster(
            photo_path=args.photo,
            setup_lines=args.setup,
            struck_word=args.struck,
            correction_lines=args.correction,
            attribution=args.attribution,
            out_path=args.out,
            grayscale=not args.color,
        )
    elif args.command == "thumbnail":
        lines = [(line, ds.CORAL_BRIGHT if i == len(args.headline) - 1 else ds.WHITE)
                 for i, line in enumerate(args.headline)]
        t.podcast_thumbnail(
            photo_path=args.photo, tag_text=args.tag, headline_lines=lines,
            subtext=args.subtext, out_path=args.out,
        )
    elif args.command == "quote-card":
        quote_lines = [(q, i < len(args.quote) - 1) for i, q in enumerate(args.quote)]
        t.quote_card(
            photo_path=args.photo, handle=args.handle, quote_lines=quote_lines,
            cta_text=args.cta, out_path=args.out,
        )

    print(f"Saved: {args.out}")


if __name__ == "__main__":
    main()
