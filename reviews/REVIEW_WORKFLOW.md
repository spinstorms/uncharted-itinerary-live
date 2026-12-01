# The Uncharted Itinerary — Transcript-to-Review Workflow

This workflow turns your exported YouTube video transcripts and first-hand stay notes into authentic, long-form written hotel reviews on `https://uncharteditinerary.com/reviews/<slug>/` without ever inventing generic filler or fabricated logistics.

---

## Folder Structure

- `reviews/template.md` — Master Markdown template (frontmatter + required sections).
- `reviews/posts/<slug>.md` — Your finished, published Markdown reviews (one file per hotel; filename `<slug>.md` matches the StayOdds slug where possible).
- `reviews/index.html` — Auto-generated hub page at `/reviews/`.
- `reviews/<slug>/index.html` — Auto-generated long-form HTML article with `Article` + `Review` JSON-LD, embedded YouTube video, 6-category scorecard, logistics box, pros/cons, and cross-link to `https://stayodds.com/stayodds/<slug>/`.
- `scripts/build_reviews.py` — Builds all review HTML pages, updates `/reviews/index.html`, and refreshes `sitemap.xml`.

---

## Step-by-Step Publishing Process

### Step 1: Gather Raw Inputs
Collect two things for a hotel you personally stayed at:
1. **Exported YouTube transcript** (plain text or SRT from YouTube Studio).
2. **Quick stay notes** (5–10 bullet points covering details you may not have said on camera: stay month/year, exact room category paid/booked, cash or points, transfer cost/time, beach entry & water depth, and your 6-category scores out of 5).

### Step 2: Draft the Markdown File (`reviews/posts/<slug>.md`)
Copy `reviews/template.md` to `reviews/posts/<slug>.md` and draft using the **Strict Anti-Filler Rules** below:

1. **Zero invented facts:** Every detail (room number/category, pool temperature, beach slope/depth, transfer duration/price, restaurant names, dish impressions, butler responsiveness) must come directly from the transcript or your stay notes.
2. **Flag gaps explicitly:** If a practical detail (e.g., water depth at low tide, transfer fee, or Wi-Fi speed) is not mentioned in the transcript or notes, write `[CONFIRM FROM STAY NOTES]` instead of guessing. Never publish a file while `[CONFIRM` placeholders remain.
3. **Never fabricate scores:** Only fill in numeric `/5` scores for `value`, `room`, `facilities`, `resort_feel`, `food`, and `service_communication` that you explicitly assigned. Leave any unscored category as `null` (the builder omits `null` rows cleanly).
4. **Write like a real guest, not a brochure:** Avoid cliché filler (*"nestled in lush tropical gardens"*, *"unparalleled luxury"*, *"culinary journey"*). Use concrete observations from the stay (*"shallow knee-deep water at low tide — you need to walk 40m out to swim"*, *"buggy took 12 minutes at dinner rush"*).
5. **Target depth:** Aim for **1,000–1,800 words** of genuine first-hand detail across the six pillars and practical logistics.

### Step 3: Build & Verify Locally
Run:
```bash
python3 scripts/build_reviews.py
python3 scripts/prerender_hub_home.py
```
`build_reviews.py` will:
- Reject any post that still contains `[CONFIRM` markers (so unverified drafts never accidentally go live).
- Render `/reviews/<slug>/index.html` with `Article` + `Review` JSON-LD, responsive YouTube embed, 6-category scorecard, logistics summary, and direct StayOdds cross-link.
- Rebuild `/reviews/index.html` and update `sitemap.xml`.

### Step 4: Commit & Push
```bash
git add reviews/ sitemap.xml index.html
git commit -m "content(reviews): publish written review for <Hotel Name>"
git push origin main
```
