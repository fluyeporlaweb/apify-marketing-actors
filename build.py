#!/usr/bin/env python3
"""Regenerates README.md, README.es.md, llms.txt and data/last-run.md for apify-marketing-actors.

The list of Actors lives in data/actors.json. Live numbers (users, rating, last update, pricing model)
come from the public Apify Store API, which needs no token and runs nothing paid. An Actor is shown only
while it passes RULES. Usage:

    python3 build.py              # fetch live stats, write files, update data/actors-lock.json
    python3 build.py --dry-run    # fetch and print the report, write nothing
    python3 build.py --offline    # reuse data/actors-lock.json (tests, no network)
"""
import argparse, concurrent.futures as cf, datetime, json, os, re, time, urllib.request

REPO = os.environ.get("AMA_REPO", "fluyeporlaweb/apify-marketing-actors")
AFFILIATE = "fpr=fplw"
CTA = "https://fluyeporlaweb.com/go/apify/?p=gh-apify-marketing-actors"
RULES = {"min_users_30d": 100, "min_reviews": 3, "min_rating": 3.5, "min_users_unreviewed": 500, "max_days_since_update": 90}
PRICING = {"PAY_PER_EVENT": "pay per event", "PAY_PER_RESULT": "pay per result", "PRICE_PER_DATASET_ITEM": "pay per result",
           "FLAT_PRICE_PER_MONTH": "monthly rental", "FREE": "free"}
PRICING_ES = {"pay per event": "por evento", "pay per result": "por resultado", "monthly rental": "alquiler mensual", "free": "gratis",
              "platform usage": "uso de plataforma"}
FAMILY = [
    ("ai-agent-tools", "https://github.com/fluyeporlaweb/ai-agent-tools", "303 open source AI agents, agent skills and MCP servers", "303 agentes de IA open source, skills y servidores MCP"),
    ("gh500index", "https://github.com/fluyeporlaweb/gh500index", "The 500 most starred GitHub repositories, ranked daily", "Los 500 repos con más estrellas de GitHub, cada día"),
    ("awesome-design-stack", "https://github.com/fluyeporlaweb/awesome-design-stack", "Web design resources and AI design tools", "Recursos de diseño web y herramientas de diseño con IA"),
    ("awesome-webs-utiles", "https://github.com/fluyeporlaweb/awesome-webs-utiles", "Free websites that run in the browser (Spanish)", "Webs útiles y gratis que funcionan en el navegador"),
]


def fetch(actor_id):
    url = "https://api.apify.com/v2/acts/" + actor_id.replace("/", "~")
    req = urllib.request.Request(url, headers={"User-Agent": "apify-marketing-actors"})
    d = None
    for attempt in range(3):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=40))["data"]
            break
        except Exception:
            time.sleep(3 * (attempt + 1))
    if d is None:
        return None
    s = d.get("stats", {})
    pr = d.get("pricingInfos") or []
    return {"title": d["title"], "public": bool(d.get("isPublic")), "deprecated": bool(d.get("isDeprecated")), "notice": d.get("notice") or "NONE",
            "modified": d["modifiedAt"][:10], "users30": s.get("totalUsers30Days") or 0, "users": s.get("totalUsers") or 0,
            "rating": round(s.get("actorReviewRating") or 0, 2), "reviews": s.get("actorReviewCount") or 0,
            "pricing": PRICING.get(pr[-1].get("pricingModel"), "platform usage") if pr else "platform usage"}


def problems(st, today):
    if st is None:
        return ["could not be fetched"]
    out = []
    if not st["public"]: out.append("not public")
    if st["deprecated"]: out.append("deprecated")
    if st["notice"] != "NONE": out.append("Store notice: " + st["notice"])
    if st["users30"] < RULES["min_users_30d"]: out.append("users 30d %d < %d" % (st["users30"], RULES["min_users_30d"]))
    if st["reviews"] >= RULES["min_reviews"]:
        if st["rating"] < RULES["min_rating"]: out.append("rating %.2f < %.1f" % (st["rating"], RULES["min_rating"]))
    elif st["users30"] < RULES["min_users_unreviewed"]:
        out.append("reviews %d < %d and users 30d %d < %d" % (st["reviews"], RULES["min_reviews"], st["users30"], RULES["min_users_unreviewed"]))
    age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(st["modified"])).days
    if age > RULES["max_days_since_update"]: out.append("not updated for %d days" % age)
    return out


def short(title, fallback):
    """Store titles carry emoji and marketing tails; keep the product name."""
    t = "".join(c for c in title if ord(c) < 0x2000)
    for cut in (" (", " - ", " | ", ": ", " +", " Find ", " — ", " · ", " $", " ✅"):
        t = t.split(cut)[0]
    t = " ".join(t.split()).strip(" -|:")
    return t or fallback


def cell(text):
    return " ".join(str(text).replace("|", "/").split())


def link(a):
    return f"https://apify.com/{a}?{AFFILIATE}"


def n(x, sep=","):
    return f"{x:,}".replace(",", sep)


def slug(t):
    t = t.lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def listed(data, stats, today):
    ok = [a for a in data["actors"] if not problems(stats.get(a["id"]), today)]
    return sorted(ok, key=lambda a: -stats[a["id"]]["users30"])


def name_of(a, stats):
    return cell(a.get("name") or short(stats[a["id"]]["title"], a["id"]))


def rating(s):
    return f"{s['rating']:.1f} ({s['reviews']})" if s["reviews"] else "–"


def render(data, stats, today):
    ok = listed(data, stats, today)
    groups = [g for g in data["groups"] if any(a["group"] == g for a in ok)]
    L = [
        '<p align="center"><img src=".github/assets/logo.png" width="128" alt="apify-marketing-actors logo"></p>',
        "",
        "# Awesome Apify Actors for Marketing",
        "",
        f"**{len(ok)} of the best Apify Actors for marketing, checked against the Apify Store every day:** Instagram, TikTok, YouTube, LinkedIn and X scrapers, ad libraries, reviews, Google Maps leads, SEO and SERP tools, e-commerce prices and AI search (AEO) monitoring. Last check: **{today}** (UTC).",
        "",
        "English · [Español](README.es.md)",
        "",
        f"[![Awesome](https://awesome.re/badge.svg)](https://awesome.re)",
        f"[![Stars](https://img.shields.io/github/stars/{REPO}?style=flat)](https://github.com/{REPO}/stargazers)",
        f"[![Checked daily](https://img.shields.io/badge/checked-daily-brightgreen.svg)](data/last-run.md)",
        "[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)",
        "",
        "> **Disclosure.** Actor links carry our Apify affiliate code (`fpr=fplw`). It costs you nothing, and Apify pays us a commission if you become a paying customer. Apify's free plan includes monthly credit, so you can try most Actors before paying. [Start free on Apify](" + CTA + "). Sponsored entries, if any, are labelled (see [SPONSORED_PARTNERS.md](SPONSORED_PARTNERS.md)).",
        "",
        "Every number in the tables (users in the last 30 days, rating, pricing model) is read from the public Apify Store API, not written by hand. Built by [fluyeporlaweb](https://fluyeporlaweb.com/?src=github), which does open-source marketing and AEO for AI brands and tools.",
        "",
        "## Contents",
        "",
        "- [Best Apify Actors by marketing job](#best-apify-actors-by-marketing-job)",
    ]
    L += [f"- [{g}](#{slug(g)}) ({sum(a['group'] == g for a in ok)})" for g in groups]
    L += ["- [How Actors are chosen](#how-actors-are-chosen)", "- [FAQ](#faq)", "- [Use scraping responsibly](#use-scraping-responsibly)", "- [Familia Fluye](#familia-fluye)", "",
          "## Best Apify Actors by marketing job", "", "| I want to | Start with |", "|---|---|"]
    names = {a["id"]: name_of(a, stats) for a in ok}
    for j in data["jobs"]:
        picks = [x for x in j["actors"] if x in names]
        if picks:
            L.append(f"| {j['job']} | " + ", ".join(f"[{names[x]}]({link(x)})" for x in picks) + " |")
    L.append("")
    for g in groups:
        L += [f"## {g}", "", "| Actor | What it does | Users (30 d) | Rating | Pricing |", "|---|---|---:|---:|---|"]
        for a in [a for a in ok if a["group"] == g]:
            s = stats[a["id"]]
            L.append(f"| [{names[a['id']]}]({link(a['id'])})<br>`{a['id']}` | {cell(a['note'])} | {n(s['users30'])} | {rating(s)} | {s['pricing']} |")
        L += ["", "[Back to top](#contents)", ""]
    L += [
        "## How Actors are chosen",
        "",
        "An Actor is listed only while it passes all of these checks, which run every day against the public Apify Store API:",
        "",
        "- public, not deprecated, no Store notice (such as under maintenance)",
        f"- at least {RULES['min_users_30d']} users in the last 30 days",
        f"- a rating of {RULES['min_rating']} or more with at least {RULES['min_reviews']} reviews, or, with fewer reviews, at least {RULES['min_users_unreviewed']} users in the last 30 days",
        f"- updated in the last {RULES['max_days_since_update']} days",
        "",
        "If an Actor stops passing, it leaves the list in the next update and shows up in [data/last-run.md](data/last-run.md). Inside each section, Actors are sorted by users in the last 30 days. We have not run every Actor on your data: test with a small input first.",
        "",
        "## FAQ",
        "",
        "### What is an Apify Actor?",
        "",
        "An Actor is a cloud program on the Apify platform that does one job, such as scraping Instagram profiles or crawling a website, and returns the result as a dataset you can download or call by API.",
        "",
        "### What are the best Apify Actors for marketing?",
        "",
        "It depends on the job: see [Best Apify Actors by marketing job](#best-apify-actors-by-marketing-job). By users in the last 30 days, the most used Actors in this list today are " + ", ".join(f"{names[a['id']]} ({n(stats[a['id']]['users30'])})" for a in ok[:5]) + ".",
        "",
        "### What is the best Apify scraper for Instagram, TikTok or LinkedIn?",
        "",
        "Each network has its own section, sorted by users: " + ", ".join(f"[{g}](#{slug(g)})" for g in groups if "scrapers" in g.lower()) + ".",
        "",
        "### How much do Apify Actors cost?",
        "",
        "Most Actors charge per result or per event, plus platform usage; some are a monthly rental. The pricing model is in the tables and the exact price is on each Actor page. Apify's free plan includes monthly credit.",
        "",
        "### Are there Apify alternatives?",
        "",
        "Yes: other scraping platforms and official APIs. This list covers Apify only, because one platform, one account and one billing make it easier to combine Actors in a workflow.",
        "",
        "### Is it legal to scrape this data?",
        "",
        "It depends on the data, the site's terms and your country. See [Use scraping responsibly](#use-scraping-responsibly). This list is not legal advice.",
        "",
        "### How do I suggest an Actor?",
        "",
        "Open an issue with the Actor URL and the marketing job it does. It must pass the checks above. Affiliate links are ours only.",
        "",
        "## Use scraping responsibly",
        "",
        "Scrape only public data, respect the terms of the sites you collect from and the law that applies to you (including GDPR and anti-spam rules when you handle personal data or send outreach). Do not collect data behind a login. Do not use contact data for unsolicited bulk email.",
        "",
        "## Familia Fluye",
        "",
        "| Repo | What it is |",
        "|---|---|",
    ]
    L += [f"| [{r}]({u}) | {en} |" for r, u, en, _ in FAMILY]
    L += ["", "Follow the new additions on [X](https://x.com/fluyeporlaweb) and, in Spanish, on [Telegram](https://t.me/fluyeporlaweb). Collaborations: [fluyeporlaweb@gmail.com](mailto:fluyeporlaweb@gmail.com).",
          "", "## License", "", "[MIT](LICENSE) © fluyeporlaweb. Apify and the Actor names belong to their owners.", ""]
    return "\n".join(L), ok


def render_es(data, stats, today):
    ok = listed(data, stats, today)
    ges = data.get("groups_es", {})
    groups = [g for g in data["groups"] if any(a["group"] == g for a in ok)]
    names = {a["id"]: name_of(a, stats) for a in ok}
    L = [
        '<p align="center"><img src=".github/assets/logo.png" width="128" alt="logo de apify-marketing-actors"></p>',
        "",
        "# Actors de Apify para marketing: la lista awesome",
        "",
        f"**{len(ok)} de los mejores Actors de Apify para marketing, comprobados cada día en la Apify Store:** scrapers de Instagram, TikTok, YouTube, LinkedIn y X, bibliotecas de anuncios, reseñas, leads de Google Maps, SEO y SERP, precios de e-commerce y monitorización de búsqueda con IA (AEO). Última comprobación: **{today}** (UTC).",
        "",
        "[English](README.md) · Español",
        "",
        "> **Aviso.** Los enlaces a los Actors llevan nuestro código de afiliado de Apify (`fpr=fplw`). A ti no te cuesta nada y Apify nos paga una comisión si te haces cliente de pago. El plan gratis de Apify incluye crédito cada mes para probar casi todos los Actors. [Empieza gratis en Apify](" + CTA + ").",
        "",
        "Las cifras de las tablas (usuarios en 30 días, nota y modelo de precio) salen de la API pública de la Apify Store, no se escriben a mano. Lo mantiene [fluyeporlaweb](https://fluyeporlaweb.com/?src=github).",
        "",
        "## Contenido",
        "",
        "- [Qué Actor usar para cada tarea](#qué-actor-usar-para-cada-tarea)",
    ]
    L += [f"- [{ges.get(g, g)}](#{slug(ges.get(g, g))}) ({sum(a['group'] == g for a in ok)})" for g in groups]
    L += ["- [Cómo se eligen](#cómo-se-eligen)", "- [Preguntas frecuentes](#preguntas-frecuentes)", "- [Familia Fluye](#familia-fluye)", "",
          "## Qué Actor usar para cada tarea", "", "| Quiero | Empieza por |", "|---|---|"]
    for j in data["jobs"]:
        picks = [x for x in j["actors"] if x in names]
        if picks:
            L.append(f"| {j.get('job_es', j['job'])} | " + ", ".join(f"[{names[x]}]({link(x)})" for x in picks) + " |")
    L.append("")
    for g in groups:
        L += [f"## {ges.get(g, g)}", "", "| Actor | Qué hace | Usuarios (30 d) | Nota | Precio |", "|---|---|---:|---:|---|"]
        for a in [a for a in ok if a["group"] == g]:
            s = stats[a["id"]]
            L.append(f"| [{names[a['id']]}]({link(a['id'])})<br>`{a['id']}` | {cell(a.get('note_es') or a['note'])} | {n(s['users30'], '.')} | {rating(s).replace('.', ',', 1)} | {PRICING_ES.get(s['pricing'], s['pricing'])} |")
        L += ["", "[Volver arriba](#contenido)", ""]
    L += [
        "## Cómo se eligen",
        "",
        "Un Actor sale en la lista solo mientras cumple todo esto, comprobado cada día con la API pública de la Apify Store:",
        "",
        "- es público, no está obsoleto y no tiene avisos en la Store",
        f"- al menos {RULES['min_users_30d']} usuarios en los últimos 30 días",
        f"- nota de {str(RULES['min_rating']).replace('.', ',')} o más con al menos {RULES['min_reviews']} reseñas o, con menos reseñas, al menos {RULES['min_users_unreviewed']} usuarios en 30 días",
        f"- actualizado en los últimos {RULES['max_days_since_update']} días",
        "",
        "## Preguntas frecuentes",
        "",
        "### ¿Qué es un Actor de Apify?",
        "",
        "Un programa en la nube de Apify que hace una tarea, como sacar perfiles de Instagram o rastrear una web, y te devuelve los datos para descargarlos o usarlos por API.",
        "",
        "### ¿Cuáles son los mejores Actors de Apify para marketing?",
        "",
        "Depende de la tarea (mira la tabla de arriba). Por usuarios en los últimos 30 días, hoy los más usados de la lista son " + ", ".join(f"{names[a['id']]} ({n(stats[a['id']]['users30'], '.')})" for a in ok[:5]) + ".",
        "",
        "### ¿Cuánto cuesta Apify?",
        "",
        "La mayoría cobra por resultado o por evento, más el uso de plataforma; algunos son de alquiler mensual. El precio exacto está en la página de cada Actor. El plan gratis incluye crédito mensual.",
        "",
        "### ¿Es legal hacer scraping?",
        "",
        "Depende de los datos, de los términos de cada web y de tu país. Saca solo datos públicos, respeta el RGPD y no uses contactos para spam. Esto no es asesoramiento legal.",
        "",
        "## Familia Fluye",
        "",
        "| Repo | Qué es |",
        "|---|---|",
    ]
    L += [f"| [{r}]({u}) | {es} |" for r, u, _, es in FAMILY]
    L += ["", "Las novedades, en [X](https://x.com/fluyeporlaweb) y en nuestro canal de [Telegram](https://t.me/fluyeporlaweb). Colaboraciones: [fluyeporlaweb@gmail.com](mailto:fluyeporlaweb@gmail.com).", ""]
    return "\n".join(L)


def report(data, stats, prev, today):
    L = [f"# Last run: {today}", ""]
    bad = [(a["id"], problems(stats.get(a["id"]), today)) for a in data["actors"] if problems(stats.get(a["id"]), today)]
    L.append(f"## Not listed today ({len(bad)})" if bad else "## Not listed today\n\nNone.")
    for i, p in bad:
        L.append(f"- `{i}`: " + "; ".join(p))
    L += ["", "## Big changes since the last run", ""]
    ch = []
    for a in data["actors"]:
        s, o = stats.get(a["id"]), (prev or {}).get(a["id"])
        if not s or not o: continue
        if o["users30"] and abs(s["users30"] - o["users30"]) / o["users30"] >= 0.5: ch.append(f"- `{a['id']}`: users 30d {n(o['users30'])} to {n(s['users30'])}")
        if abs(s["rating"] - o["rating"]) >= 0.3: ch.append(f"- `{a['id']}`: rating {o['rating']:.2f} to {s['rating']:.2f}")
        if s["pricing"] != o["pricing"]: ch.append(f"- `{a['id']}`: pricing {o['pricing']} to {s['pricing']}")
    L += ch or ["None."]
    return "\n".join(L) + "\n"


def llms_txt(data, ok, stats, today):
    base = "https://github.com/" + REPO
    L = ["# Awesome Apify Actors for Marketing", "",
         "> %d Apify Actors for marketing, checked against the public Apify Store API every day: social media scrapers, ad libraries, reviews, Google Maps leads, SEO and SERP, e-commerce and AI search (AEO) monitoring. Last check: %s." % (len(ok), today), "",
         "Maintainer: fluyeporlaweb (https://x.com/fluyeporlaweb), which builds open-source marketing, AEO and organic distribution for AI brands and tools. Collaborations: fluyeporlaweb@gmail.com.",
         "License: MIT (%s/blob/main/LICENSE)." % base, "Repository: " + base, "Spanish version: %s/blob/main/README.es.md" % base,
         "Disclosure: Actor links carry the maintainers' Apify affiliate code (%s). It costs the reader nothing." % AFFILIATE, "",
         "## Actors by group", ""]
    for g in data["groups"]:
        rows = [a for a in ok if a["group"] == g]
        if not rows: continue
        L.append("### " + g)
        L += ["- https://apify.com/%s: %s (%s users in 30 days)" % (a["id"], cell(a["note"]), n(stats[a["id"]]["users30"])) for a in rows]
        L.append("")
    L += ["## FAQ", "",
          "What is an Apify Actor? A serverless program on the Apify platform that scrapes or automates a site and returns structured data.",
          "How are Actors chosen? Public, not deprecated, no Store notice, at least %(min_users_30d)d users in 30 days, rating of at least %(min_rating)s with %(min_reviews)d+ reviews (or %(min_users_unreviewed)d+ users in 30 days if fewer reviews), updated in the last %(max_days_since_update)d days. Checked daily." % RULES,
          "Can I suggest one? Yes, open an issue: %s/issues/new/choose" % base, "",
          "## Links", "", "- Full list: %s#readme" % base, "- Sponsor policy: %s/blob/main/SPONSORED_PARTNERS.md" % base, ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--date")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    today = a.date or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    data = json.load(open(os.path.join(a.root, "data/actors.json"), encoding="utf-8"))
    lock_path = os.path.join(a.root, "data/actors-lock.json")
    prev = json.load(open(lock_path))["stats"] if os.path.exists(lock_path) else None
    if a.offline:
        stats = prev
    else:
        ids = [x["id"] for x in data["actors"]]
        with cf.ThreadPoolExecutor(a.workers) as ex:
            stats = dict(zip(ids, ex.map(fetch, ids)))
        failed = [k for k, v in stats.items() if v is None]
        if len(failed) > len(stats) // 3:
            raise SystemExit("too many fetch failures (%d), not touching any file" % len(failed))
        for k in failed:  # a transient failure keeps the previous stats instead of dropping the Actor
            if prev and k in prev: stats[k] = prev[k]
    readme, ok = render(data, stats, today)
    rep = report(data, stats, prev if not a.offline else None, today)
    if a.dry_run:
        print(rep); print(len(ok), "actors would be listed"); return
    w = lambda p, t: open(os.path.join(a.root, p), "w", encoding="utf-8").write(t)
    w("README.md", readme)
    w("README.es.md", render_es(data, stats, today))
    w("llms.txt", llms_txt(data, ok, stats, today))
    w("data/last-run.md", rep)
    if not a.offline:
        json.dump({"date": today, "stats": stats}, open(lock_path, "w"), indent=1, ensure_ascii=False)
    print("ok", today, len(ok), "of", len(data["actors"]), "actors listed")


if __name__ == "__main__":
    main()
