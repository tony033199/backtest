"""Compose the v2 report from the shared v1 helpers and the v2 body.

Usage: python -I scripts/06_build_html_v2.py <results_v2_json> <scripts_dir> <output_html>
"""
import json
import os
import sys

MARKER = "/* ---------- verdict logic ---------- */"
V1_LINE = "const ev = DATA.events, st = DATA.tier1_stats, base = DATA.baseline, strict = DATA.tier1_strict, M = DATA.meta, C = DATA.calibration;"
V2_LINE = "const ev = DATA.events, st = DATA.stats, base = DATA.baseline, strict = DATA.strict, M = DATA.meta, C = DATA.calibration;"
PRINT_CSS = """
  @page { size: 508mm 285.75mm; margin: 0; }
  @media print {
    html, body { background: #08171E !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    .no-print { display: none !important; }
    #app { max-width: none !important; width: 1920px; padding: 24px 32px; }
    section, header { break-inside: avoid; page-break-inside: avoid; }
    table.data tr { break-inside: avoid; }
    .print-break { break-before: page; }
  }
</style>"""


def main(results_path, scripts_dir, output):
    results = json.load(open(results_path, encoding="utf-8"))
    payload = json.dumps(results, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    head = open(os.path.join(scripts_dir, "template.html"), encoding="utf-8").read().split(MARKER)[0]
    for required in (V1_LINE, "</style>", "<title>0050 Dip-Buying Event Study</title>", "__DATA__"):
        if required not in head:
            raise SystemExit("shared template changed: missing " + required)
    head = head.replace(V1_LINE, V2_LINE).replace("<title>0050 Dip-Buying Event Study</title>", "<title>0050 Dip-Buying Study v2</title>")
    head = head.replace("</style>", PRINT_CSS, 1).replace("__DATA__", payload)
    body = open(os.path.join(scripts_dir, "template_v2_body.js"), encoding="utf-8").read()
    with open(output, "w", encoding="utf-8") as handle:
        handle.write(head + body)
    print("wrote", output)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
