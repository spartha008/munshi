# Munshi — Natural Presenter Cue-Card (10 + 5 Min Jury Round)

**Team Degen** (Mohammed Amees & Girish Kumara M) · **#7 in Rural FMCG & Logistics** · **Sun, Dec 20, 2026**  
**Goal:** Glance, don't read. Talk like a founder showing something you actually built and tested.  
**Timing:** **4:00** Intro PPT (`Slides 1–7`) → **5:40** Live Demo → **0:20** Close → **5:00** Q&A

---

## Pre-Slot (When `#5 Kernal 500` & `#6 Fantastic Four` Are Called)
- Refresh `https://munshi-oqyk.onrender.com/admin` privately (**log in before sharing screen**)
- Pre-onboard `+1 555 150 7484`: `Hi` → `1` → `MA Provision Store` → **`Kuvempunagar, Mysuru`** → `Start Agency` → **`Tuesday`** → `5000`
- Keep **Bill #1** (`C:\vvce\Projects\RV\Demo_Bills\1.jpg`) unused until the live demo
- Notepad ready:
  ```text
  scheme haldiram bhujia 12+1
  expiry aashirvaad atta 25 dec
  order
  ```
- Backup tab ready: `https://youtu.be/SruHyjQaIV8` · Do Not Disturb **ON**

---

## Part 1 — Intro PPT (`0:00 – 4:00` · Speak Naturally!)

### Slide 1 · Cover (`0:00 – 0:20`)
- "Hey everyone — Mohammed and Girish, Team Degen."
- "This is **Munshi**: the clerk every kirana used to have, rebuilt on WhatsApp. Zero app, zero typing."
- "Four quick minutes of context, then we'll run it live right in front of you."

### Slide 2 · Problem (`0:20 – 0:55`)
- **Numbers:** `15–20%` cash trapped in dead stock · `₹5k–₹10k/mo` expiring · `0` billing history.
- **Core insight:** *"Dead stock isn't a memory problem — it's a cash-allocation problem."*
- **Two culprits:** *"Buy 12, get 1 free"* schemes + customer **udhaar** in the khata.
- **Why others fail:** POS apps die in 3 days (nobody types ₹5 sales) · Khata ignores stock · Quick commerce competes *against* the shop.

### Slide 3 · Architecture (`0:55 – 1:45`)
- Point across the 7 boxes: *"Observe → Normalise → Reason → Propose → **Hard OK Gate** → Act → Learn."*
- **Key line #1 (Zero LLM Math):** *"Opus reads messy bills, Sarvam hears Kannada/Hindi/English voice notes, cheap Haiku normalises names — **Python does every single rupee of math.**"*
- **Key line #2 (Hard Guardrails):** `ApprovalRequired` exception if no OK in 48h · `1%` bill reconcile · `SHA-256` photo dedup · max `3` yes/no Qs/day · UPI names stripped · `k ≥ 3` privacy.

### Slide 4 · Decision Engine (`1:45 – 2:30`)
- Skim the 4 left cards quickly:
  1. Velocity from bills + voice counts (with stockout censoring + `±15–50%` bands)
  2. Budget = cash + UPI + age-weighted udhaar − dues
  3. Greedy margin allocator + festival uplift *(tease: "watch what happens live today with **Christmas 5 days away**!")*
  4. FIFO expiry + `shelf_life_days` fallback
- **Point right (Haldiram 12+1):** *"Saves ₹50, locks **₹600 for 87 days** on a **60-day shelf life** → **SKIP**. And if bought anyway, 14-day sell-through under 70% flips future calls automatically."*

### Slide 5 · Dial (a16z speedrun) Validation (`2:30 – 3:15`)
- *"Quick story we're pretty proud of — Omri, CTO of **Dial** (a16z speedrun), actually found our repo and emailed us."*
- **Point top email:** *"His point: if the 7 AM order sits unread till 9:30, **a notification waits — a call interrupts.**"*
- *"So we built it on `feat/dial-integration` — read-receipt check across Meta + Dial, then an AI voice call nudge. Tested live to my own phone."*
- **Point bottom email:** *"He loved it and looped in **CEO Gal Dayan**, who called the read-receipt pattern 'exact' and offered a pilot bonus. For today we stay lean: Meta WhatsApp ₹0 + Dial voice $3/mo."*

### Slide 6 · Business Model (`3:15 – 3:50`)
- **Punchline:** *"The kirana pays **₹0 forever**."*
- Rescuing 20–30% expiry saves **₹1,000–₹3,000/mo** → shops stick.
- Cost to serve: **~₹210 (~$2.50)/mo** (Opus weekly bills, 40× cheaper Haiku text, Sarvam).
- Who pays: **Distributors & FMCG** at **₹300/mo blended** for clean orders + `k ≥ 3` beat demand → **30% → 70% margin** with caching · **₹5 Cr ARR** at 1% of 1.4M digitizing kiranas.
- Verified on real Mysuru Start Agency bills · **91+ tests passing**.

### Slide 7 · Transition (`3:50 – 4:00`)
- *"Enough slides — let's run it live on WhatsApp + Render."* → **Switch to Split Screen!**

---

## Part 2 — Live Demo (`4:00 – 9:40` · Show, Don't Lecture!)

1. **Seeded Overview (`4:00 – 4:35`)** — Click **`Sri Lakshmi Stores`** in `/admin`
   - Flash **`Ledger`** → **`Expiry`** → **`Area demand`**.
   - *"Quick peek at a shop 3 weeks in — velocity bands, FIFO return alerts, and 3 shops in Kuvempunagar."*

2. **Real Bill Photo (`4:35 – 5:45`)** — Select **`MA Provision Store`** → **`Agent trace`** → Drag **`1.jpg`** into WhatsApp
   - Talk while Claude reads: *"Real ₹2,205 Start Agency slip from Mysuru — 1% total check, SHA-256 dedup, auto-SKU creation."*
   - On reply: tap **`Yes`** if asked one question (*"Notice the 3-questions/day cap firing live!"*).
   - Hit **`Refresh`** → point at `parse_bill → normalise_item → update_stock → score_expiry`.

3. **Voice Note (`5:45 – 6:40`)** — Hold mic **0.5s**, say clearly: **`"Maggi noodles khatam ... Parle G, two packs left"`**
   - *"Sarvam transcribes Hinglish/Kannada/English with shop keyterms — no typing."*
   - Tap **`Yes`** if asked → **`Refresh`** → open **`Ledger`** → point at `Parle-G: 2 left`.

4. **Scheme Trap + Expiry (`6:40 – 7:45`)**
   - Send **`scheme haldiram bhujia 12+1`** → *"Instant deterministic **SKIP** — ₹600 locked 87 days vs 60-day shelf life."*
   - Send **`expiry aashirvaad atta 25 dec`** → **`Refresh`** → open **`Expiry`** tab (*"5 days left → live bundle rescue logged!"*).

5. **Order + Live Christmas Moment + OK Gate (`7:45 – 8:55`)** — Open **`Orders`** tab
   - Send **`order`** → **PAUSE on the reply!**
   - *"Nobody mentioned Christmas — it's Dec 20, so Munshi automatically added **+35% on biscuits (`15–55%` band)** + nearby shop velocity."*
   - *"Still nothing sent until I tap OK."* → Tap **`OK, send ✅`** → **`Refresh`** → turns green!

6. **Area Demand CSV (`8:55 – 9:40` — jump here IMMEDIATELY at the 9-min warning!)**
   - Click **`Area demand`** → hover **`Area demand report (CSV)`**.
   - *"Once 3 shops share a locality, this powers Day-1 cold start and B2B beat demand — no single shop ever exposed."*

### Close (`9:40 – 10:00`)
- *"Live on WhatsApp and Render, tested on real Mysuru bills, zero LLM math, hard OK gate, and Dial voice nudges ready for our 10-shop pilot. Thanks — happy to take questions!"*

---

## Part 3 — Q&A Pocket Bullets (`10:00 – 15:00` · Keep Each Answer < 25 sec!)
- **Velocity without POS:** `(units_in − Δ shelf_count) / days`, stockout censoring when `count == 0`, `±15–50%` bands.
- **Hallucinations / bad orders:** Zero LLM math · `1%` bill reconcile · `ApprovalRequired` exception inside 48h.
- **Why distributors won't fight SKIP:** Dead stock comes back as expired returns & bad debt; clean beat orders + `k ≥ 3` demand save them money.
- **₹210/mo unit cost:** Opus only ~40 bills/mo; Haiku is 40× cheaper for text/translation; kirana pays ₹0, B2B pays ₹300/mo.
- **Cold start & privacy:** `k ≥ 3` locality median + festival calendar · UPI strips payer names · `POOL` only reveals names after both say yes.
- **Unread 7 AM order:** `feat/dial-integration` rings the owner at 9:30 AM only if Meta/Dial shows no `read` receipt.
- **Meta 5-number limit:** Meta Business Verification post-entity (~₹0 replies, ~₹0.12 templates), OR Dial WhatsApp adapter to skip approval waits.
- **Scaling SQLite:** Fine for 10–100+ shop pilots; 17 standard relational tables behind `db.py` → drop-in Postgres + workers.
- **vs Khatabook / Udaan:** Khatabook = debt only · Udaan = conflict of interest (pushes own stock) · Munshi = independent cash clerk.
- **Backup if glitch happens:** Voice misheard → *"Good proof it won't guess below 0.8!"* then type `parle-g 2 left` · Duplicate bill → `2.jpg` · Network drop → `youtu.be/SruHyjQaIV8` or **Slide 8 Appendix**.
