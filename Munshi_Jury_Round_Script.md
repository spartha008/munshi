# Munshi — Tech4Bharat Online Jury Round Master Script (15 Minutes)

**Team:** Team Degen (Mohammed Amees & Girish Kumara M)  
**Theme:** Rural FMCG & Logistics · Problem 5.1 (*Kiranas tie up cash in dead stock while running out of what sells*)  
**Date & Exact Slot:** **Sunday, 20th December 2026 · 6:00 PM – 6:15 PM IST** *(7th of 8 teams; right after `fantastic four`, before `star platinum`)*  
**Format:** **10 min** (4 min Intro PPT + 5:40 min LIVE Demo + 20s Close) + **5 min Q&A**  
**Deck to Present:** `Munshi_Jury_Round_Intro.pptx` (6 core intro slides + 1 Appendix slide for Q&A)

---

## 0. Master 15-Minute Timeline (`6:00 PM – 6:15 PM`)

| Clock Time | Elapsed | Segment | Screen Shown | Target Duration |
|---|---|---|---|---|
| **6:00:00 – 6:00:25** | `0:00 – 0:25` | Slide 1 — Cover & Hook | PPT Slide 1 | 25 sec |
| **6:00:25 – 6:01:05** | `0:25 – 1:05` | Slide 2 — Problem & Cash-Allocation Insight | PPT Slide 2 | 40 sec |
| **6:01:05 – 6:02:00** | `1:05 – 2:00` | Slide 3 — 7-Stage Agent Loop & Hard Guardrails | PPT Slide 3 | 55 sec |
| **6:02:00 – 6:02:50** | `2:00 – 2:50` | Slide 4 — Deterministic Math & `12+1` Scheme Trap | PPT Slide 4 | 50 sec |
| **6:02:50 – 6:03:40** | `2:50 – 3:40` | Slide 5 — Business Model, Proof & Next Phase (Dial) | PPT Slide 5 | 50 sec |
| **6:03:40 – 6:04:00** | `3:40 – 4:00` | Slide 6 — Live Demo Transition | PPT Slide 6 → Switch Screen | 20 sec |
| **6:04:00 – 6:04:35** | `4:00 – 4:35` | Live Demo 1 — Pre-Seeded Shop Tour (`Sri Lakshmi`) | `/admin` (Right) + WA (Left) | 35 sec |
| **6:04:35 – 6:05:45** | `4:35 – 5:45` | Live Demo 2 — Real Start Agency Bill Photo | WA + `/admin` `Agent trace` | 1 min 10 sec |
| **6:05:45 – 6:06:40** | `5:45 – 6:40` | Live Demo 3 — Voice Shelf Check (Sarvam STT) | WA + `/admin` `Ledger` | 55 sec |
| **6:06:40 – 6:07:45** | `6:40 – 7:45` | Live Demo 4 — Scheme `SKIP` + Live Expiry Rescue | WA + `/admin` `Expiry` | 1 min 05 sec |
| **6:07:45 – 6:08:55** | `7:45 – 8:55` | Live Demo 5 — **Christmas Uplift Order** + `OK` Gate | WA + `/admin` `Orders` | 1 min 10 sec |
| **6:08:55 – 6:09:40** | `8:55 – 9:40` | Live Demo 6 — `k ≥ 3` Area Demand Report CSV | `/admin` `Area demand` | 45 sec |
| **6:09:40 – 6:10:00** | `9:40 – 10:00` | Sharp Close & Hand-off to Jury | Split Screen or Slide 6 | 20 sec |
| **6:10:00 – 6:15:00** | `10:00 – 15:00` | Jury Q&A (Slide 7 Appendix ready if needed) | Screen / Slide 7 | 5 min |

> **Golden rule:** If you're at `4:15` on Slide 5, skip Slide 6 reading and immediately switch to the live demo! Judges score live working software far higher than slides.

---

## 1. Pre-Slot Setup Checklist (`5:40 PM – 5:58 PM`)

Do every single step below **before** `6:00 PM` (especially while `fantastic four` presents at `5:40 PM`):

1. **Confirm Meta Webhook** points to:
   - Callback URL: `https://munshi-oqyk.onrender.com/webhook`
   - Verify token: `<your WHATSAPP_VERIFY_TOKEN from .env>` (confirm `messages` is Subscribed)
2. **Wake Up Render & Keep It Warm** (Free tier sleeps after ~15 min idle):
   - Open `https://munshi-oqyk.onrender.com/` (Tab 1) and `https://munshi-oqyk.onrender.com/admin` (Tab 2).
   - Log in to `/admin` privately **before** sharing your screen (so nobody sees the password prompt).
   - Refresh `/admin` once at **5:50 PM** and once at **5:57 PM** so it responds instantaneously at `6:00 PM`!
3. **Pre-Onboard Your Demo Phone Once (So Onboarding Doesn't Eat Live Time!):**
   - Text `"Hi"` to **`+1 555 150 7484`** on WhatsApp and finish the 6 setup replies:
     - Language: `1` (English)
     - Shop name: `MA Provision Store`
     - Area/Locality: **`Kuvempunagar, Mysuru`** *(CRITICAL — gives instant `k ≥ 3` velocity + Christmas uplift from the 3 seeded shops!)*
     - Distributor: `Start Agency`
     - Salesman day: `Tuesday` *(NOT Sunday, so morning auto-order doesn't pop up early!)*
     - Weekly cash budget: `5000`
   - **DO NOT upload Bill #1 yet!** Keep `3454951fd3e84fe5a1e04188416c2d9c.jpg` unused so SHA-256 deduplication does not block it live!
4. **Have Files & Copy-Paste Commands Ready in Notepad:**
   - Bill photo ready to drag into WhatsApp Web:  
     `c:\vvce\Projects\RV\munshi\uploads\3454951fd3e84fe5a1e04188416c2d9c.jpg`
   - Copy-paste messages (exact strings tested against Munshi):
     ```text
     scheme haldiram bhujia 12+1
     expiry aashirvaad atta 25 dec
     order
     ```
5. **Window Layout:**
   - Window A: `Munshi_Jury_Round_Intro.pptx` in Slide Show view.
   - Window B (Split Screen ready behind PowerPoint):
     - **Left 50%:** WhatsApp Web open to Munshi (`+1 555 150 7484`).
     - **Right 50%:** Chrome Tab 2 logged into `https://munshi-oqyk.onrender.com/admin`.
   - Window C (Emergency backup tab): `https://youtu.be/SruHyjQaIV8` paused at `0:00`.
   - Turn **Windows Do Not Disturb ON**. Close extra tabs/notifications. Mute notifications on your phone.

*(Tip if presenting as a duo: **Mohammed** delivers Slides 1–3 + Live Demo; **Girish** delivers Slides 4–5 + monitors `/admin` clicks/refresh and helps answer Business/Q&A! Or solo presenter reads straight through cleanly.)*

---

## 2. Part A — Exact Intro PPT Script (`6:00 – 6:04 PM` · 4 Minutes)

### `6:00:00 – 6:00:25` · Slide 1 — Cover & Hook *(25 sec)*
> **[SHOW: Slide 1]**  
> "Good evening jury members. We are **Team Degen** — Mohammed Amees and Girish Kumara — presenting **Munshi** for Problem 5.1 under Rural FMCG and Logistics.
>
> *Munshi* is the clerk every kirana used to have — rebuilt as a **WhatsApp-native AI agent** that keeps a shop's cash out of dead stock, with **zero app install and zero manual sale typing**.
>
> We'll spend just **four minutes** on the problem, architecture, and business model, and then run Munshi **live** on WhatsApp and our deployed Render console for the rest of our ten minutes."

---

### `6:00:25 – 6:01:05` · Slide 2 — Problem & Cash-Allocation Insight *(40 sec)*
> **[CLICK → Slide 2]**  
> "The problem brief highlights three harsh realities: kiranas tie up **15 to 20 percent** of their working capital in dead stock, lose **₹5,000 to ₹10,000** to expired goods every single month, and have **zero digital POS history** to learn from.
>
> Our core insight is simple: **dead stock is a cash-allocation problem, not a memory problem.** Two real forces decide what a kirana buys, and normal inventory apps ignore both:
> 1. **The salesman's scheme** — *'buy 12, get 1 free'* looks like free profit, so it traps working capital on the shelf until packs expire.
> 2. **Customer udhaar** — credit stuck in the khata means less liquid cash for fast movers on salesman morning.
>
> Existing **POS apps** fail within days because owners serve customers, not screens — they won't type every ₹5 biscuit sale. **Khata apps** track debt, not shelf velocity or expiry. And **quick commerce** competes *against* the kirana. Munshi fits inside what the shop already does on WhatsApp."

---

### `6:01:05 – 6:02:00` · Slide 3 — Agentic Architecture & Hard Guardrails *(55 sec)*
> **[CLICK → Slide 3]**  
> "Here is how Munshi works under the hood — a **7-stage agent loop**: **Observe, Normalise, Reason, Propose, Owner OK Gate, Act, and Learn** — with every tool call audited in SQLite WAL mode.
>
> We built this around two strict engineering principles:
>
> **First: Zero LLM Math.** LLMs are great at reading messy real-world inputs, not doing accounting. So **Claude Opus 5.5** parses wholesale bill photos into strict JSON, **Sarvam AI `saaras:v4`** transcribes Kannada, Hindi, and code-mixed voice notes with shop-specific keyterm boosting, and **40× cheaper Claude Haiku 5.5** handles item-name normalisation and native replies. **Every single rupee, velocity, budget, expiry, and scheme verdict runs in deterministic Python.**
>
> **Second: Hard guardrails in code.** Our `send_order()` tool literally raises an **`ApprovalRequired` exception** unless the owner explicitly approves within 48 hours — there is no auto-ordering path anywhere. We reconcile bill totals within **1%**, deduplicate photos using **SHA-256 hashing**, ask **at most 3 yes/no questions a day**, strip payer names from UPI SMS (`raw = NULL`), and enforce **`k ≥ 3` shop anonymity** on shared locality demand."

---

### `6:02:00 – 6:02:50` · Slide 4 — Deterministic Decision Engine & Scheme Refusal *(50 sec)*
> **[CLICK → Slide 4]**  
> "Four deterministic rules drive every recommendation:
> - **Mass-balance velocity:** units purchased minus change in shelf counts divided by window days — with **stockout censoring** when count hits zero and explicit **±15 to 50% confidence bands**, priced at the shop's latest paid bill rate.
> - **Real cash budget:** minimum of owner cap and galla cash plus incoming UPI plus **age-weighted udhaar** minus dues.
> - **Greedy margin allocator with festival uplifts:** prioritizes items by daily rupee margin up to 7 days of cover — and watch our live demo in two minutes, because **today is December 20, five days before Christmas**, so the **+35% Christmas biscuit uplift** will trigger **automatically**!
> - **FIFO batch expiry rescue:** oldest batch sells first, with a conservative `received_on + shelf_life_days` fallback when thermal bills omit expiry.
>
> On the right is the exact scheme you'll watch Munshi refuse live: **Haldiram's Aloo Bhujia, buy 12 get 1 free**. It saves **₹50**, but locks **₹600 for 87 days** against a **60-day shelf life**. Verdict: **SKIP** — or pool with a neighbour. And if a shop buys a scheme anyway, Munshi checks sell-through **14 days later** and flips future verdicts if under **70%** sold."

---

### `6:02:50 – 6:03:40` · Slide 5 — Business Model, Proof & Next Phase *(50 sec)*
> **[CLICK → Slide 5]**  
> "Here is why Munshi sustains itself at scale: **the kirana never pays.**
>
> India has **12 to 13 million kiranas** losing over **₹72,000 crore a year** in expiry waste. Rescuing just 20 to 30% saves a shop **₹1,000 to ₹3,000 every month**. Using tiered model routing — Opus only for ~40 weekly bill photos and cheap Haiku for ~150 text calls plus Sarvam STT — our cost to serve is **~₹210 (~$2.50) per shop per month**.
>
> Who pays? **Distributors and FMCG brands** at an illustrative **₹300/shop/month blended B2B ARPU** — getting clean pre-approved orders, fewer expired returns, and anonymised `k ≥ 3` beat-level demand reports. Gross margin scales from **30% to ~70%** with prompt caching; reaching just **1%** of India's 1.4 million digitizing kiranas gives **₹5 crore ARR**.
>
> On the right: Munshi is already verified on **real Start Agency wholesale bills** from Mysuru with **91 automated unit tests passing on `main`**. Post-submission, on branch `feat/dial-integration`, we also built a **read-receipt-gated 9:30 AM AI voice call nudge** with Dial — so if an owner hasn't even read the 7 AM WhatsApp proposal, a short phone call interrupts them before the salesman arrives."

---

### `6:03:40 – 6:04:00` · Slide 6 — Switch to Live Demo *(20 sec)*
> **[CLICK → Slide 6]**  
> "Enough slides — let's run Munshi **live**. I'm switching to our live split-screen: **WhatsApp Web** on the left, and our live Render operator console (`/admin`) on the right — hitting Meta WhatsApp Cloud API, Claude, and Sarvam AI in real time."
>
> **[ACTION: Switch screen share from PowerPoint to Split-Screen Browser (WhatsApp Web Left | `munshi-oqyk.onrender.com/admin` Right).]**

---

## 3. Part B — Exact Live Demo Script (`6:04 – 6:09:40 PM` · 5 Min 40 Sec)

### `6:04:00 – 6:04:35` · Shot 1 — Quick Seeded Shop Tour (`Sri Lakshmi Stores`) *(35 sec)*
> **DO THIS:** In `/admin` (Right), click **`Sri Lakshmi Stores`**. Quickly click **`Ledger`**, then **`Expiry`**, then **`Area demand`**.
>
> **SAY THIS:**  
> "First, to show what a shop looks like after three weeks of use — here is **`Sri Lakshmi Stores`**, pre-seeded on our live Render console with 23 SKUs and two neighbouring shops in **Kuvempunagar, Mysuru**.  
> Look at **`Ledger`** — velocity with confidence bands and days of cover.  
> Look at **`Expiry`** — FIFO batches flagged with concrete **8 AM return-window** actions and rupees saved.  
> And notice **`Area demand`** — because 3 shops share `Kuvempunagar`, anonymised `k ≥ 3` demand is active immediately. Now let's switch to a fresh shop — **`MA Provision Store`** — and run every step **live**."

---

### `6:04:35 – 6:05:45` · Shot 2 — Real Start Agency Bill Photo *(1 min 10 sec)*
> **DO THIS:**
> 1. Select **`MA Provision Store`** in `/admin` (Right) → click **`Agent trace`**.
> 2. Drag `3454951fd3e84fe5a1e04188416c2d9c.jpg` (Start Agency ₹2,205 bill) into **WhatsApp Web** (Left) and hit Send.
> 3. Wait ~5–10 sec while Munshi processes. *(Keep talking smoothly while Claude Opus parses it!)*
> 4. When Munshi replies with 8 items & ₹2,205 total: **IF it asks a `yes/no` reconciliation or alias question** (e.g., *"Is 'Maggi Noodles (Pack)' Maggi 2-Minute Noodles 70g?"*), tap **`Yes`** cleanly! Notice the `(3 more questions saved for later — I ask at most three a day.)` message too!
> 5. Click **`Refresh`** in `/admin` → scroll slowly over **`parse_bill → normalise_item → update_stock → score_expiry`** in **`Agent trace`**.
>
> **SAY THIS:**  
> "Step one: a delivery arrives. The owner snaps a photo of the distributor bill on WhatsApp — this is a **real Start Agency wholesale bill** from Mysuru for **₹2,205**, with discount and GST.  
> While it reads, remember what happens in code: **Claude Opus** extracts strict JSON, checks `(lines − discount + tax)` within **1%**, runs **SHA-256 deduplication** so resending a bill never doubles stock, and creates new shop SKUs automatically for unseen items.  
> Look at that reply — **all 8 items extracted**, and notice our ergonomics guardrail kicking in live: *only one yes/no question right now, the rest queued because Munshi asks at most three a day.*  
> And here in **`Agent trace`** on the right, every tool call is logged and auditable — `parse_bill`, `normalise_item`, `update_stock`, `score_expiry`."

---

### `6:05:45 – 6:06:40` · Shot 3 — Voice Shelf Check (`Sarvam AI saaras:v4`) *(55 sec)*
> **DO THIS:**
> 1. Click the **WhatsApp Web mic icon** (Left), **wait 0.5 seconds**, and speak clearly:  
>    **`"Maggi noodles khatam ... Parle G, two packs left"`**  
>    *(Pause half a second between phrases and 0.5s before releasing!)*
> 2. Wait ~3–4 seconds for Munshi's `Noted:` reply *(if it asks a `yes/no` confirmation for Maggi, tap **`Yes`** cleanly)*.
> 3. Click **`Refresh`** in `/admin` → switch to **`Ledger`** tab.
>
> **SAY THIS:**  
> "Step two: walking the shelf. No typing — just a 3-second voice note in Hinglish, Kannada, or English: *'Maggi noodles khatam ... Parle-G, two packs left.'*  
> **Sarvam AI `saaras:v4`** transcribes code-mixed speech using up to 50 keyterms from this shop's inventory. Our **status-word clause splitter** separates unpunctuated phrases without breaking numbers like `₹2,205.00`, and **per-shop alias memory** remembers every item the owner confirms.  
> Look at the **`Ledger`** tab on the right — **`Parle-G` drops to 2 left** immediately with velocity pulled from the `k = 3` nearby shops (`~7.0/day`)."

*(Fallback if mic mishears once: don't panic! Smile and say "Great chance to show our safety rail — when confidence drops, Munshi refuses to guess on the ledger," and type `parle-g 2 left` or re-record slowly once!)*

---

### `6:06:40 – 6:07:45` · Shot 4 — Scheme Trap Refusal & Live Expiry Rescue *(1 min 05 sec)*
> **DO THIS:**
> 1. Paste & send in WhatsApp (Left): **`scheme haldiram bhujia 12+1`**  
>    → Show Munshi's **`SKIP`** reply (`locks ₹600 for 87 days to save ₹50; shelf life is only 60 days`).
> 2. Paste & send in WhatsApp (Left): **`expiry aashirvaad atta 25 dec`**  
>    → Show Munshi's instant alert (`Noted: Aashirvaad Atta 5 kg expires 25 Dec (5 days left). ... → bundle 1 with a fast mover.`).
> 3. Click **`Refresh`** in `/admin` → click **`Expiry`** tab so the live Aashirvaad Atta risk alert appears!
>
> **SAY THIS:**  
> "Step three: stopping dead stock before it enters the shop.  
> Suppose the salesman offers **'buy 12, get 1 free'** on Haldiram's Aloo Bhujia. Watch what happens when I send **`scheme haldiram bhujia 12+1`**.  
> Munshi replies **`SKIP`** — it calculates that this locks **₹600 for 87 days** to save **₹50**, longer than its **60-day shelf life**, and tells the owner to buy normally instead.  
> Now, thermal bills rarely print expiry dates. So Munshi combines a conservative **`received_on + shelf_life_days`** fallback with a one-line WhatsApp command: **`expiry aashirvaad atta 25 dec`**.  
> Immediately — **5 days left, bundle 1 with a fast mover** — and over in `/admin` **`Expiry`**, the alert and rescue reminder are already logged."

---

### `6:07:45 – 6:08:55` · Shot 5 — **Live Christmas Uplift Order & Hard `OK` Gate** *(1 min 10 sec)*
> **DO THIS:**
> 1. In `/admin` (Right), click the **`Orders`** tab on **`MA Provision Store`**.
> 2. Paste & send in WhatsApp (Left): **`order`**.
> 3. **PAUSE 3 seconds on the order reply** — point your mouse directly at **`Christmas on 25 Dec: +35% (15–55%)`** and **`estimate from shops nearby`**!
> 4. Tap **`OK, send ✅`** in WhatsApp (Left).
> 5. Click **`Refresh`** in `/admin` **`Orders`** tab so the status flips green (`Approved by the owner's message "ok"`).
>
> **SAY THIS:**  
> "Now watch the heart of Munshi. When I type **`order`** — normally sent automatically at **7 AM** on salesman morning — look closely at what appeared live on WhatsApp:  
> **1. Nobody asked about Christmas!** Because **today is December 20 — 5 days before Christmas** — Munshi automatically applied our **regional festival uplift (`+35%`, with a `15–55%` confidence band)** on biscuits, jumping `Parle-G` from 48 to **72 packs**, alongside the **`estimate from shops nearby`** cohort band.  
> **2. Nothing has been sent yet.** Even if an LLM tried, `send_order()` throws `ApprovalRequired` until the owner taps **`OK, send`**.  
> Let me tap **`OK, send`** right now… refresh **`Orders`** in `/admin`… and boom: lifecycle recorded — **`proposed → owner OK → approved`** — and since Star Agency has no WhatsApp number saved yet, Munshi cleanly hands the owner a ready-to-forward message instead of silently failing."

---

### `6:08:55 – 6:09:40` · Shot 6 — Privacy-First `k ≥ 3` Area Demand CSV *(45 sec)*
> **DO THIS:**
> 1. Click **`Area demand`** tab in `/admin` (Right) so **`Kuvempunagar, Mysuru`** rows appear cleanly.
> 2. Hover your mouse over **`Area demand report (CSV)`** at top right (optionally click to download!).
>
> **SAY THIS:**  
> "Finally, here is our **B2B monetization engine** running live. Because at least **3 onboarded shops (`k ≥ 3`)** share `Kuvempunagar, Mysuru`, Munshi unlocks anonymised **next-week beat demand** with low–high confidence bands — **never exposing any individual shop's numbers**.  
> This same CSV feeds **distributors** for smarter truck loading and **FMCG brands** instead of blind `12+1` scheme dumping — letting the kirana pay **₹0 forever**."

---

### `6:09:40 – 6:10:00` · Sharp Close *(20 sec)*
> **SAY THIS:**  
> "To wrap up: Munshi is live today on **WhatsApp and Render**, verified on **real Mysuru wholesale bills**, backed by **91 automated tests**, and built with strict **zero-LLM-math** and **human-in-the-loop** guardrails — with read-receipt voice-call nudges already built on **`feat/dial-integration`** for our 10-shop pilot. Thank you — we're ready for your questions!"

---

## 4. Part C — Jury Q&A Cheat-Sheet (`6:10 – 6:15 PM` · 5 Minutes)

Keep every answer **20–30 seconds max** (crisp, direct, one technical detail + one number):

1. **"How do you calculate daily sales if nobody logs cash sales on a POS?"**  
   > "We use a **mass-balance ledger equation**: `(units_purchased − Δ shelf_count) / window_days` combining distributor bill photos with 30-second voice shelf counts. When an item hits zero (`count_end == 0`), we flag **stockout censoring** so true demand isn't underestimated, and attach explicit `±15%` to `±50%` confidence bands based on data age."

2. **"Can Claude hallucinate prices, totals, or place a bad order?"**  
   > "No — **zero LLM math**. Claude Opus only extracts structured JSON from bill photos, which Python reconciles against `(lines − discount + tax)` within **1%** (retrying once on mismatch). All budgets, FIFO expiry, and scheme rules run in pure Python. And `send_order()` physically raises `ApprovalRequired` unless `orders.status == 'approved'` with explicit owner text within **48 hours**."

3. **"Why would distributors use Munshi if it tells kiranas to `SKIP` their `12+1` schemes?"**  
   > "Because dead stock hurts distributors too — it comes back as **expired returns, damaged credit notes, and unpaid dues**. Distributors want clean pre-approved fast-mover orders on WhatsApp and weekly **`k ≥ 3` beat-demand reports** so their vans carry what actually sells."

4. **"How does `~₹210 (~$2.50)/shop/month` AI cost work on kirana margins?"**  
   > "By **tiered model routing**: heavy vision (`Claude Opus`) only runs ~40 times a month on weekly bills; everyday phrase matching and Kannada/Hindi replies run on **40× cheaper `Haiku`** plus Sarvam STT. The **kirana pays ₹0**; B2B distributors and FMCG brands pay an illustrative **₹300/shop/month** (30% margin today → **~70%** with prompt caching)."

5. **"How do you handle a new shop on Day 1 (cold start) without violating privacy?"**  
   > "Once **≥3 onboarded shops (`k ≥ 3`)** share a normalised `locality_key`, new shops inherit the **anonymised median cohort velocity** (like you just saw live with `Parle-G ~7.0/day`), combined with regional festival uplifts. Forwarded UPI SMS strip payer names (`raw = NULL`), and neighbour scheme pooling (`POOL`) only shares shop names after **both** owners reply `yes`."

6. **"What if the owner ignores the 7 AM WhatsApp order before the salesman arrives?"**  
   > "In our submitted build, proposals expire cleanly after 48h and never auto-send. Beyond that, on branch **`feat/dial-integration`**, we already built and tested a **read-receipt-gated 9:30 AM AI voice call nudge** using Dial — if neither Meta nor Dial reports `read`, a short call in the owner's language asks them to check WhatsApp and tap OK (silent if already read)."

7. **"How do you onboard past Meta's 5-number test limit for a real 10-shop pilot?"**  
   > "Two clean paths: (1) complete Meta Business Verification once partnered with a distributor/legal entity (service replies in 24h are **₹0** on Meta; utility templates ~₹0.12 each), or (2) plug in our already-built **Dial WhatsApp adapter** (`feat/dial-integration`) to skip weeks of Meta approval during early pilots."

8. **"Can SQLite handle scaling to 1,000+ shops?"**  
   > "SQLite WAL mode easily handles single-beat pilots (10–100+ shops) with zero ops overhead and fast reads/writes. Because our schema is 17 standard relational tables behind `db.py` in a containerized FastAPI service (`Dockerfile`), migrating to **managed Postgres + async queue workers** is a clean drop-in upgrade when volume scales."

9. **"Why wouldn't Khatabook, Udaan, or Blinkit/Zepto just do this?"**  
   > "**Khatabook** tracks customer debt, not SKU velocity or FIFO batch expiry. **Udaan** is a B2B marketplace pushing its own inventory — a conflict of interest with refusing bad schemes. **Quick commerce** competes *against* the kirana. Munshi is an **independent, owner-first cash clerk** working across local distributors."

10. **"What did real-world testing teach you that surprised you?"**  
    > *(Click **Slide 7 Appendix** if helpful!)* "Testing on real **Start Agency** bills from Mysuru exposed four bugs no mock data catches: thermal slips omitting expiry dates (drove our `shelf_life_days` fallback + WhatsApp expiry commands), mixed discounts + GST (drove our 1% reconciliation retry), outgoing distributor UPI transfers polluting sales, and unpunctuated voice transcripts (drove our status-word clause splitter preserving `₹2,205.00`)."

---

## 5. Emergency Backup Plan (Stay Calm If Anything Glitches!)

| Glitch | Exact 3-Second Recovery |
|---|---|
| **Render takes >10s on first click** | Stall smoothly talking about `Zero-LLM-Math` / `HMAC-SHA256`, or refresh once (it stays awake after first hit). |
| **Voice note misheard over Meet mic** | Say *"Good test of our safety rail — when confidence is low, Munshi refuses to guess on the ledger!"*, then send a crisp slow re-record OR type `parle-g 2 left`. |
| **Bill photo hits duplicate SHA-256** | Use backup Bill #2: `c:\vvce\Projects\RV\munshi\uploads\fb69432df79648fc855b6e06fa0ba06b.jpg` (different bill hash!). |
| **Meta Webhook lags / Internet drops** | Instantly switch to **Tab C (`https://youtu.be/SruHyjQaIV8`)** or **Slide 7 Appendix** (`admin_orders.png` & `admin_ledger.png`) and narrate the exact live outputs. |
| **Do NOT show** | Never display `ADMIN_PASSWORD` on shared screen — log into `/admin` at `5:50 PM` **before** sharing! |
