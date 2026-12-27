"""The HTML. Every value goes through esc(). A None is left out, never shown as 0."""

from datetime import datetime, timedelta, timezone
from html import escape

NO_KEY = (
    '<p class="notice">Set <code>OUSHODH_API_KEY</code> in <code>.env</code>, then start again. Get a free key: '
    '<a href="https://app.oushodh.dev/keys">https://app.oushodh.dev/keys</a></p>'
)
DHAKA = timezone(timedelta(hours=6))


def esc(value):
    return escape(str(value), quote=True)


def date_text(saved):
    """ "2026-12-27T08:05:00Z" becomes "27 Dec, 2026, 14:05", in Dhaka time."""
    d = datetime.strptime(saved, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(DHAKA)
    return f"{d.day} {d:%b}, {d.year}, {d:%H:%M}"


def page(title, content, has_key):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{esc(title)}</title>
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="top"><a href="/">Prescriptions</a></header>
<main>
{"" if has_key else NO_KEY}
<h1>{esc(title)}</h1>
{content}
</main>
<footer>Not medical advice: the data describes medicines. The prescriber decides.</footer>
</body>
</html>"""


def write_page(recent):
    rows = "".join(
        f'<li><a href="/prescriptions/{p["id"]}">{esc(p["patient_ref"])}</a><span>No. {p["id"]}</span>'
        f'<span class="quiet">{date_text(p["created_at"])}</span></li>'
        for p in recent
    )
    return f"""<div class="field">
<label for="ref">Patient reference</label>
<input id="ref" maxlength="80" autocomplete="off" aria-describedby="ref-help">
<p class="quiet" id="ref-help">A case number, not a name or a phone number.</p>
</div>
<div class="field" id="search" data-medicine-search>
<label for="medicine">Add a medicine</label>
<input id="medicine" role="combobox" aria-expanded="false" aria-controls="medicine-list" aria-autocomplete="list"
 autocomplete="off" spellcheck="false" maxlength="100">
<input type="hidden">
<ul class="options" id="medicine-list" role="listbox" aria-label="Medicines" hidden></ul>
<p class="quiet" role="status"></p>
</div>
<div id="lines"></div>
<button type="button" id="save">Save prescription</button>
<p class="error" id="error" role="alert"></p>
<h2>Saved prescriptions</h2>
<ul class="rows">{rows}</ul>
<script type="module" src="/medicine-search.js"></script>
<script type="module" src="/prescription.js"></script>"""


def fact(name, value):
    return f"<div><dt>{esc(name)}</dt><dd>{esc(value)}</dd></div>" if value else ""


def read_page(prescription, medicines):
    """The saved words, then what the API says about each medicine now. A medicine it cannot give is not in the dict."""
    sections = []
    for line in prescription["lines"]:
        m = medicines.get(line["uuid"])
        details = (
            fact("Generic name", m["generic_name"])
            + fact("Strength", m["strength"])
            + fact("Dosage form", m["dosage_form"])
            + fact("Manufacturer", (m["manufacturer"] or {}).get("name"))
            if m
            else ""
        )
        sections.append(
            f'<section class="line"><h3>{esc(line["product_name"])}</h3><dl class="facts">'
            f"{fact('Dose', line['dose'])}{fact('Directions', line['directions'])}{details}</dl>"
            + ("" if m else '<p class="quiet">Medicine details are not available right now.</p>')
            + "</section>"
        )
    saved = f"Patient reference: {esc(prescription['patient_ref'])}. Saved on {date_text(prescription['created_at'])}"
    return f'<p class="quiet">{saved} (Dhaka time).</p>{"".join(sections)}'
