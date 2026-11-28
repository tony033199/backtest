"""Embed results.json into the template and write the standalone report.

Usage: python -I scripts/04_build_html.py <results_json> <template_html> <output_html>
"""
import json
import sys


def main(results_path, template_path, output_path):
    results = json.load(open(results_path, encoding="utf-8"))
    payload = json.dumps(results, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    template = open(template_path, encoding="utf-8").read()
    if "__DATA__" not in template:
        raise SystemExit("template has no data placeholder")
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(template.replace("__DATA__", payload))
    print("wrote", output_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
