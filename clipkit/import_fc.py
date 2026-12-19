"""Import a Firecrawl job export (jsonl) into clipkit/data/transcripts."""
import json, sys, csv, pathlib
src, kit = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out = kit / "data" / "transcripts"; out.mkdir(parents=True, exist_ok=True)
meta = {r["id"]: r for r in csv.DictReader(open(kit / "data" / "clips.csv", encoding="utf-8"))}
index = out / "index.jsonl"
done = {json.loads(l)["id"] for l in index.read_text(encoding="utf-8").splitlines() if l.strip()} if index.exists() else set()
ok = none = bad = 0; langs = {}
with index.open("a", encoding="utf-8") as fh:
    for line in open(src, encoding="utf-8"):
        row = json.loads(line)
        try:
            d = json.loads(row["content"])
            d = d["results"][0]["data"]
        except Exception:
            bad += 1; continue
        vid, text = d.get("video_id"), (d.get("full_text") or "").strip()
        if not vid or vid in done: continue
        if not d.get("has_transcript") or not text:
            none += 1; continue
        (out / f"{vid}.txt").write_text(text + "\n", encoding="utf-8")
        m = meta.get(vid, {})
        lang = d.get("language_code"); langs[lang] = langs.get(lang, 0) + 1
        fh.write(json.dumps({"url": m.get("url") or d.get("url"), "id": vid, "source": "captions-" + str(d.get("kind")),
            "language": lang, "words": len(text.split()), "frames": 0, "title": d.get("title") or m.get("title"),
            "uploader": m.get("channel"), "duration_s": m.get("duration_s"), "views": float(m["views"]) if m.get("views") else None},
            ensure_ascii=False) + "\n")
        done.add(vid); ok += 1
print("imported", ok, "no transcript", none, "unparsed", bad, "languages", langs, "total", len(done))
