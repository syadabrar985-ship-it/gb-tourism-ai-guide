#!/usr/bin/env python3
"""Build the GB Tourism AI Guide knowledge base.

Sources (public, scraped politely with delays):
  * Official Gilgit-Baltistan tourism site: https://visitgilgitbaltistan.gov.pk/
    (discover, districts, destinations, FAQs, events, info desk, contact)
  * Wikipedia plain-text extracts (via the official API) for the major
    destinations, valleys, lakes, parks and roads of Gilgit-Baltistan.
  * A small set of authored general-guidance notes (seasons, packing,
    safety, sample itineraries, approximate road distances). These are
    labelled as general guidance in the metadata and deliberately avoid
    claiming current hotel prices or live road conditions.

Output: index.faiss (BAAI/bge-m3, 1024-dim, normalized, IndexFlatIP)
        metadata.json (schema below)

    {
      "created_at": ISO-8601 UTC,
      "embedding_model": "BAAI/bge-m3",
      "embedding_dimension": 1024,
      "total_vectors": N,
      "normalize_embeddings": true,
      "chunks": [
        {"chunk_id", "document_id", "chunk_index", "title", "content",
         "source_url", "document_type", "date_collected"}, ...
      ]
    }

Usage:
    python build_index.py [--out DIR] [--skip-embed]
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

DATE_COLLECTED = "2026-12-21"
MODEL_NAME = "BAAI/bge-m3"
DIMENSION = 1024
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
REQUEST_DELAY = 1.5  # seconds between requests (polite)
HEADERS = {"User-Agent": "GBTourismAIGuide/1.0 (educational RAG project)"}

OFFICIAL_BASE = "https://visitgilgitbaltistan.gov.pk"
OFFICIAL_PAGES = [
    ("/", "Visit Gilgit-Baltistan — Official Tourism"),
    ("/pages/discover-gb", "Discover Gilgit-Baltistan"),
    ("/pages/about-us", "About GB Tourism"),
    ("/pages/our-districts", "Tourist Destinations and Districts"),
    ("/pages/faqs", "Tourist FAQs"),
    ("/pages/info-desk", "Tourist Info Desk"),
    ("/pages/contact", "GB Tourism Contact"),
    ("/pages/annual-events-calendar-tourism", "Annual Tourism Events Calendar"),
    ("/pages/background-history", "Background and History of Gilgit-Baltistan"),
] + [
    (f"/district/id/{i}", f"District Guide {i} — Visit Gilgit-Baltistan")
    for i in range(1, 11)
] + [
    ("/categories/posts/1/5", "Importance of Gilgit-Baltistan"),
    ("/categories/posts/1/4", "Kargah Buddha"),
    ("/categories/posts/1/3", "Fairy Meadows (Official Tourism)"),
    ("/categories/posts/1/2", "Deosai National Park (Official Tourism)"),
    ("/categories/posts/1/1", "K2 (Official Tourism)"),
]

WIKIPEDIA_TITLES = [
    "Gilgit-Baltistan", "Skardu", "Hunza Valley", "Gilgit", "Khaplu",
    "Shigar", "Deosai National Park", "Attabad Lake", "Passu",
    "Fairy Meadows", "Naltar Valley", "Astore Valley", "Diamer District",
    "Ghizer District", "Nagar Valley", "Ghanche District", "Baltistan",
    "Karakoram Highway", "Khunjerab Pass", "Shangrila Resort",
    "Upper Kachura Lake", "Satpara Lake", "Altit Fort", "Baltit Fort",
    "Rakaposhi", "Nanga Parbat", "K2", "Skardu Airport",
    "Gilgit Airport", "Babusar Pass",
]

# Authored general guidance. No live prices/conditions are claimed; the
# assistant is instructed to tell users to verify current details.
GUIDANCE_DOCS = [
    (
        "Best Time to Visit Gilgit-Baltistan (General Guidance)",
        f"{OFFICIAL_BASE}/pages/faqs",
        "General guidance: The main tourist season in Gilgit-Baltistan runs "
        "roughly from April to October. Spring (April-May) brings blossom "
        "in Hunza and Nagar. Summer (June-August) is best for high places "
        "such as Deosai, Khunjerab Pass, Fairy Meadows and the Skardu "
        "valleys, when roads to high passes are most likely open. Autumn "
        "(September-October) is famous for golden poplar and apricot trees "
        "in Hunza, Nagar, Khaplu and Shigar, with clearer mountain views "
        "and fewer crowds. Winter (November-March) is very cold, many "
        "high roads and hotels close, and travel is mainly for experienced "
        "winter travellers; lower towns such as Gilgit and Skardu remain "
        "reachable in normal conditions, but flights and roads can be "
        "disrupted by snow. Always check the current weather and road "
        "status before travelling, because conditions in the mountains "
        "change quickly.",
    ),
    (
        "Sample 5-Day Skardu Itinerary (General Guidance)",
        f"{OFFICIAL_BASE}/pages/discover-gb",
        "General guidance sample itinerary for Skardu in 5 days. Day 1: "
        "Arrive in Skardu (flight from Islamabad, weather permitting, or "
        "by road), rest, visit Skardu Bazaar and the Kharpocho Fort "
        "viewpoint area. Day 2: Shangrila Resort and Upper Kachura Lake, "
        "then Lower Kachura. Day 3: Shigar Valley — Shigar Fort (Serena) "
        "and the cold desert near Skardu/Shigar. Day 4: Khaplu Valley — "
        "Khaplu Palace and Chaqchan Mosque, a long but scenic day trip, or "
        "stay overnight in Khaplu. Day 5: Satpara Lake and departure, or "
        "add Deosai National Park as an extra full day in summer with a "
        "4x4 vehicle. Keep one spare day in the plan because flights to "
        "Skardu are weather dependent and mountain roads can close "
        "temporarily after rain or landslides.",
    ),
    (
        "Sample Hunza and Gilgit Itinerary (General Guidance)",
        f"{OFFICIAL_BASE}/pages/discover-gb",
        "General guidance sample itinerary for Gilgit and Hunza. Day 1: "
        "Travel the Karakoram Highway to Gilgit, visit the Kargah Buddha "
        "and Gilgit bazaars. Day 2: Drive to Karimabad in Hunza, visit "
        "Baltit Fort and Altit Fort. Day 3: Eagle's Nest viewpoint at "
        "sunrise, then Attabad Lake for boating. Day 4: Passu cones, "
        "Hussaini Suspension Bridge and Borith Lake. Day 5: Khunjerab "
        "Pass day trip in season (passport/ID checks apply near the "
        "border), or return towards Gilgit. Add Naltar Valley for skiing "
        "in winter or its lakes in summer. Distances are approximate and "
        "driving times depend heavily on road and weather conditions.",
    ),
    (
        "Roads, Distances and Transport (General Guidance)",
        f"{OFFICIAL_BASE}/pages/faqs",
        "General guidance on transport: Gilgit-Baltistan is reached by the "
        "Karakoram Highway (KKH) from Islamabad via Abbottabad, Besham and "
        "Chilas to Gilgit (roughly 600 km, usually a long day or more of "
        "driving), by the Babusar Pass route in summer via Naran to "
        "Chilas, and by the Jaglot-Skardu Road from the KKH to Skardu. "
        "Gilgit to Karimabad (Hunza) is roughly 100 km. Flights operate "
        "from Islamabad to Gilgit and Skardu airports but are frequently "
        "delayed or cancelled by mountain weather, so keep buffer days. "
        "Inside the region, hire local jeeps/4x4 vehicles for places such "
        "as Deosai, Fairy Meadows (jeep track from Raikot Bridge), Naltar "
        "and remote valleys. Road conditions change with landslides, snow "
        "and river levels: always confirm the latest status with local "
        "authorities, hotels or drivers before starting a journey, and "
        "avoid driving mountain roads at night.",
    ),
    (
        "Hotels and Budget Guidance",
        f"{OFFICIAL_BASE}/pages/faqs",
        "General guidance on staying in Gilgit-Baltistan: Accommodation "
        "ranges from basic guest houses and hostels in towns such as "
        "Gilgit, Skardu and Karimabad, to mid-range hotels, to a small "
        "number of premium resorts and heritage properties such as fort "
        "palaces in Shigar and Khaplu and lakeside resorts near Skardu. "
        "Prices vary strongly by season, with peak summer and autumn "
        "rates much higher than winter, so this guide does not quote "
        "current prices. As general budgeting guidance only, travellers "
        "usually plan in tiers: budget guest houses, comfortable "
        "mid-range hotels, and premium resorts, and they confirm the "
        "exact rate, heating, hot water, meals and cancellation terms "
        "directly with the property before booking. Book early for "
        "summer and autumn, carry cash because card acceptance and ATMs "
        "can be limited in small valleys, and check the official GB "
        "tourism hotels listing for registered properties.",
    ),
    (
        "Altitude, Health and Safety (General Guidance)",
        f"{OFFICIAL_BASE}/pages/info-desk",
        "General guidance on altitude and safety: Many destinations are "
        "high: Skardu town is about 2,230 metres, Karimabad about 2,400 "
        "metres, Deosai plateau over 4,000 metres and Khunjerab Pass "
        "about 4,693 metres. Ascend gradually, drink water, avoid alcohol "
        "and heavy exertion on the first day at altitude, and descend and "
        "seek medical help if severe headache, vomiting or breathlessness "
        "develops. Carry sun protection, warm layers even in summer, "
        "personal medicines, and copies of your ID/passport; security "
        "checkpoints on the Karakoram Highway and near borders check "
        "documents. Foreign visitors should confirm current visa and any "
        "restricted-area permit requirements with official sources before "
        "travelling, as rules change. Respect local culture and dress "
        "modestly, ask before photographing people, and leave no litter "
        "in national parks and valleys.",
    ),
    (
        "Packing List for Gilgit-Baltistan (General Guidance)",
        f"{OFFICIAL_BASE}/pages/faqs",
        "General packing guidance: layered clothing (base layer, fleece, "
        "waterproof/windproof jacket), warm hat and gloves even in "
        "summer for high passes, sturdy walking shoes, sunscreen, "
        "sunglasses, lip balm, a reusable water bottle, power bank, "
        "torch/headlamp, basic first-aid and personal medicines, snacks "
        "for long drives, and cash in small notes. Mobile coverage is "
        "good in main towns and along parts of the Karakoram Highway but "
        "weak or absent in remote valleys and national parks, so download "
        "offline maps and tell your hotel your route. In winter add "
        "thermal layers and proper insulated boots; in summer still pack "
        "a warm layer because nights at altitude are cold.",
    ),
]


def clean_lines(text: str) -> list[str]:
    lines, seen = [], set()
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip(" \t|•·-")
        if len(line) < 25:
            continue
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        lines.append(line)
    return lines


def fetch_official(path: str, title: str) -> dict | None:
    url = OFFICIAL_BASE + path
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"  ! official fetch failed {url}: {exc}")
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "form",
                     "noscript", "svg", "button"]):
        tag.decompose()
    heading = soup.find(["h1", "h2"])
    if heading and len(heading.get_text(strip=True)) > 3:
        title = heading.get_text(" ", strip=True)[:120]
    lines = clean_lines(soup.get_text("\n"))
    text = "\n".join(lines)
    if len(text) < 200:
        print(f"  ! too little text {url} ({len(text)} chars), skipped")
        return None
    return {"title": title, "content": text, "source_url": url,
            "document_type": "official_tourism"}


def fetch_wikipedia(title: str) -> dict | None:
    params = {
        "action": "query", "prop": "extracts", "explaintext": 1,
        "exsectionformat": "plain", "titles": title, "format": "json",
        "redirects": 1,
    }
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params=params,
                         headers=HEADERS, timeout=30)
        r.raise_for_status()
        pages = r.json()["query"]["pages"]
        page = next(iter(pages.values()))
        text = page.get("extract", "")
        real_title = page.get("title", title)
    except Exception as exc:  # noqa: BLE001
        print(f"  ! wikipedia fetch failed {title}: {exc}")
        return None
    # Drop reference / see-also tails.
    text = re.split(r"\n(References|See also|External links|Further reading)\n",
                    text)[0]
    lines = clean_lines(text)
    body = "\n".join(lines)
    if len(body) < 300:
        print(f"  ! too little wikipedia text {title}, skipped")
        return None
    url = "https://en.wikipedia.org/wiki/" + real_title.replace(" ", "_")
    return {"title": real_title, "content": body, "source_url": url,
            "document_type": "wikipedia"}


def collect_documents() -> list[dict]:
    docs: list[dict] = []
    print("Fetching official GB tourism pages...")
    for path, title in OFFICIAL_PAGES:
        doc = fetch_official(path, title)
        if doc:
            docs.append(doc)
            print(f"  + {doc['title']} ({len(doc['content'])} chars)")
        time.sleep(REQUEST_DELAY)
    print("Fetching Wikipedia extracts...")
    for title in WIKIPEDIA_TITLES:
        doc = fetch_wikipedia(title)
        if doc:
            docs.append(doc)
            print(f"  + {doc['title']} ({len(doc['content'])} chars)")
        time.sleep(0.6)
    for title, url, text in GUIDANCE_DOCS:
        docs.append({"title": title, "content": text, "source_url": url,
                     "document_type": "general_guidance"})
    # Remove cross-document boilerplate lines repeated in many official pages.
    counts = Counter()
    for d in docs:
        for line in set(d["content"].splitlines()):
            counts[line] += 1
    boiler = {line for line, c in counts.items() if c >= 6 and len(line) < 220}
    for d in docs:
        d["content"] = "\n".join(
            line for line in d["content"].splitlines() if line not in boiler)
    docs = [d for d in docs if len(d["content"]) >= 150]
    seen_hashes, unique = set(), []
    for d in docs:
        h = hash(d["content"][:4000])
        if h in seen_hashes:
            continue
        seen_hashes.add(h)
        unique.append(d)
    docs = unique
    print(f"Documents kept: {len(docs)} (boilerplate lines removed: {len(boiler)})")
    return docs


def chunk_document(doc: dict, doc_id: int) -> list[dict]:
    text = doc["content"]
    chunks, start, idx = [], 0, 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            cut = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
            if cut > start + CHUNK_SIZE // 2:
                end = cut + 1
        piece = text[start:end].strip()
        if len(piece) >= 80:
            chunks.append({
                "chunk_id": f"{doc_id}-{idx}",
                "document_id": doc_id,
                "chunk_index": idx,
                "title": doc["title"],
                "content": f"{doc['title']}: {piece}",
                "source_url": doc["source_url"],
                "document_type": doc["document_type"],
                "date_collected": DATE_COLLECTED,
            })
            idx += 1
        if end >= len(text):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).parent))
    ap.add_argument("--skip-embed", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    docs = collect_documents()
    chunks: list[dict] = []
    for i, doc in enumerate(docs):
        chunks.extend(chunk_document(doc, i))
    print(f"Chunks: {len(chunks)}")

    if args.skip_embed:
        (out / "chunks_preview.json").write_text(
            json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Wrote chunks_preview.json only (--skip-embed)")
        return

    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    model.max_seq_length = 320
    embeddings = model.encode(
        [c["content"] for c in chunks], batch_size=16,
        normalize_embeddings=True, show_progress_bar=True,
    ).astype("float32")
    assert embeddings.shape == (len(chunks), DIMENSION), embeddings.shape
    index = faiss.IndexFlatIP(DIMENSION)
    index.add(embeddings)
    faiss.write_index(index, str(out / "index.faiss"))

    metadata = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "embedding_model": MODEL_NAME,
        "embedding_dimension": DIMENSION,
        "total_vectors": len(chunks),
        "normalize_embeddings": True,
        "chunks": chunks,
    }
    (out / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=1), encoding="utf-8")
    sources = Counter(c["document_type"] for c in chunks)
    print(f"Wrote index.faiss + metadata.json: {len(chunks)} vectors, {dict(sources)}")


if __name__ == "__main__":
    main()
