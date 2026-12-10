# Munshi — Mentoring Round Detailed Presenter Script
**Team Degen:** Mohammed Amees & Girish Kumara M  
**Track:** Tech4Bharat · GAVS Hackathon · Rural FMCG & Logistics · Problem 5.1 (Agentic AI)  
**Target Pitch Time:** ~6 minutes + 3-minute Live Demo + Mentor Q&A  

> **How to use this file on another device:** Open this file on your phone/tablet in portrait or landscape. Read the **Spoken Script** word-for-word, follow the **[LOOK / POINT]** cues on the slide, and use the **Live Demo & Mentor Q&A** cheat-sheet at the bottom during interaction.

---

## Slide 1 — Cover: Munshi (`~30 sec`)
**[POINT TO]** The Munshi cover title and the live landing page screenshot on the right.

**Spoken Script:**  
"Good morning/afternoon everyone. We are Team Degen — Mohammed Amees and Girish Kumara — and we are building **Munshi** for Problem 5.1: keeping a kirana's cash out of dead stock.

Munshi is the clerk every kirana used to have, rebuilt as an AI agent inside WhatsApp. The shop owner never installs an app, never opens a dashboard, and never types a single sale. Instead, Munshi reads what the shop already produces — distributor bill photos, UPI payment alerts, and 30-second voice notes in Kannada, Hindi, or English — proposes a cash-capped order before the salesman walks in, refuses schemes that lock up cash, catches expiring stock early, and **never places an order until the owner replies OK**.

What you see on the right is not a mockup — it is our live running product connected to Meta WhatsApp Cloud API, Twilio, Claude, and Sarvam AI."

---

## Slide 2 — The Problem & Our Insight (`~45 sec`)
**[POINT TO]** Top 3 red/amber/green numbers (`15–20%`, `₹5k–₹10k`, `0`) → then the two root-cause cards → then the bottom strip.

**Spoken Script:**  
"The problem brief gives us three stark numbers: kirana stores lose **15 to 20 percent** of their working capital to dead stock, see **₹5,000 to ₹10,000** worth of goods expire every single month, and have **zero** digital billing history to learn from.

Our key insight is that **dead stock is a cash-allocation problem, not a memory problem**. Two real-world forces decide what a kirana buys, and no existing software models either of them:

First, **the salesman's scheme**. A distributor walks in and says, 'Buy 12, get 1 free.' On paper it looks like free profit, so the owner buys three months of a slow-moving item. In reality, that 'free' pack is paid for twice — once in cash trapped on the shelf, and again when half the lot expires unsold.

Second, **customer udhaar**. Credit given to regular neighbourhood customers sits locked in the khata. When the salesman arrives on Thursday morning, the owner doesn't have liquid cash, so fast movers like Maggi, biscuits, and cooking oil stock out while slow inventory sits untouched.

And why do existing solutions fail? POS and inventory apps expect the owner to type in every ₹5 sale — owners serve customers, not screens, so data entry stops within a week. Khata apps track credit, but are completely blind to stock velocity, expiry, and what belongs on tomorrow's order. Quick commerce competes *against* the kirana instead of helping them. Munshi is built to be useful within a week with **zero manual sale entry**."

---

## Slide 3 — Zero-Entry Product Experience (`~45 sec`)
**[POINT TO]** Steps 1–4 on the left → then the real console screenshot on the right (`Start Agency ₹2,205` bill).

**Spoken Script:**  
"Here is how a kirana owner actually interacts with Munshi — completely inside WhatsApp.

Step 1 is a **6-question onboarding** when they say 'Hi': language choice (English, Kannada, or Hindi), shop name, area, main distributor, salesman visit day, and their weekly cash cap.

Step 2: Whenever stock arrives, they **snap a photo of the distributor bill**. No typing line items. Munshi reads every line, rate, batch, expiry, and scheme, and checks the math against the printed bill total within 1 percent.

Step 3: Whenever items run low or finish, they send a **30-second voice note** walking the shelf — for example, 'Maggi khatam, Parle-G do bache' — in Kannada, Hindi, or English, and optionally forward customer UPI SMS alerts, where we only keep the rupee amount and immediately discard names.

Step 4: At **7 AM on salesman day**, Munshi sends the proposed order capped at their cash budget, with **OK** and **Edit** buttons. Nothing leaves the shop until they say OK.

To make sure Munshi never becomes a chore, we enforce a strict ergonomics guardrail: **at most three yes/no questions per day**, asked one at a time, with any extras queued for 10 AM the next day. And every reply is translated into everyday spoken Kannada or Hindi while keeping rupee amounts, dates, and commands intact. On the right is a real screenshot from our operator console showing a real Start Agency wholesale bill photo we processed — Munshi extracted all 8 items, noticed the ₹2,170 vs ₹2,205 subtotal-tax difference, and asked one simple yes/no confirmation."

---

## Slide 4 — Agentic Architecture & Hard Guardrails (`~50 sec`)
**[POINT TO]** The 7-stage loop across the top (highlighting Stage 5 `Gate`) → then the two boxes below.

**Spoken Script:**  
"Under the hood, Munshi runs a clean 7-stage agent loop: **Observe, Normalise, Reason, Propose, Owner Gate, Act, and Learn** — and every single tool call is logged to a trace table in SQLite.

We deliberately built this with two strict engineering principles:

First, **zero LLM math**. In fintech or retail inventory, letting an LLM calculate rupee totals or stock cover causes hallucinations. So we use Claude Opus solely for reading messy bill photos, Sarvam AI for speech-to-text, and Claude Haiku for item-name normalization and translation. Every velocity, cover-day, budget, expiry, and scheme calculation runs in deterministic, unit-tested Python.

Second, **non-negotiable safety and privacy guardrails in code**:
- Our `send_order()` tool literally raises an `ApprovalRequired` exception unless the order has `status == 'approved'` and an explicit owner `approval_text` recorded within 48 hours. There is zero auto-ordering path anywhere in the codebase.
- Forwarded UPI SMS never store payer names (`raw = NULL`).
- Cold-start velocity sharing and area demand reports require **at least 3 shops** in the same locality (`k ≥ 3`), and scheme-splitting between two neighbours only reveals shop names after *both* owners reply yes."

---

## Slide 5 — Multimodal Ingestion: Bills + Voice (`~45 sec`)
**[POINT TO]** Real Start Agency bill photo on the left → middle Bill Vision card → right Voice & Alias Memory card.

**Spoken Script:**  
"Let's look closely at how Munshi handles messy real-world inputs.

On the left is an actual wholesale bill from Start Agency in Mysuru — ₹2,205 with a ₹68 discount and ₹105 GST. **Claude Opus** extracts strict JSON matching our schema: exact printed name, paid quantity, free scheme units separate from paid units, unit price, MRP, batch, and expiry. Our `reconcile()` check verifies that line totals minus discount plus tax balance within 1 percent of the printed total; if not, it automatically retries once describing the mismatch, and if still off, asks the owner. We also SHA-256 hash every photo so resending the same bill twice never doubles stock. And if an item isn't in our 23-SKU seed catalogue, Munshi automatically learns it as a shop-specific SKU.

On the voice side, **Sarvam `saaras:v4`** transcribes Kannada, Hindi, and code-mixed audio directly into Latin script, boosted with up to 50 keyterms from that shop's own inventory. Even when the transcript has no punctuation — like 'maggi khatam parle g do bache surf kam' — our clause splitter breaks it cleanly on status words without breaking numbers like `₹2,205.00`. Then resolution checks per-shop alias memory first, then Claude Haiku, then offline fuzzy matching — and if confidence is **below 0.8**, Munshi never guesses on the ledger; it asks one yes/no question and remembers that alias forever. In our live test on MA Provision Store, Munshi already learned 15 aliases and 13 new shop SKUs."

---

## Slide 6 — Deterministic Decision Engine (`~45 sec`)
**[POINT TO]** Each of the 4 cards clockwise (`Velocity & Cover`, `Cash + Udhaar + UPI Budget`, `Greedy Margin Allocator`, `FIFO Batch Expiry Rescue`).

**Spoken Script:**  
"Once inputs hit the ledger, four deterministic rules drive every recommendation:

1. **Velocity & Cover:** Across a 28-day window, velocity equals units purchased minus change in shelf counts divided by days. When an item hits zero (`count_end == 0`), we flag demand as *censored* so Munshi knows true demand may be higher. Every velocity carries a confidence band — ±15% after 14 days, ±30% for 7–13 days, and ±50% under 7 days — and orders are priced at what the shop *actually paid* on its latest bill, including when the owner edits quantities.
2. **Real Cash Budget:** Available cash is capped at the minimum of the owner's weekly cap and `cash_on_hand + incoming UPI receipts + expected_udhaar − dues`. Customer udhaar is weighted by age: 60% likely back if under 7 days, 40% under 30 days, 15% under 60 days, and 5% older.
3. **Greedy Margin Allocator:** Items are ranked by `velocity × daily rupee margin`, topping up fast movers to 7 days of cover, skipping slow movers below `0.1/day`, and trimming distributor case quantities to stay strictly inside the cash cap.
4. **FIFO Batch Expiry Rescue:** We simulate oldest-stock-sells-first across batches. If a bill omits expiry on a short-shelf-life item sitting past its cover window, we also compute a conservative estimated fallback (`received_on + shelf_life_days`), or let the owner text updates like `'expiry juice 25 dec'`. Risks trigger return-window reminders at 8 AM, or counter-discount / bundle suggestions."

---

## Slide 7 — Scheme Evaluator, Pooling & 14-Day Learning (`~40 sec`)
**[POINT TO]** Left worked example (`Haldiram's Namkeen 12+1`) → Right 3 verdict pills (`TAKE`, `POOL`, `SKIP`) and bottom learning card.

**Spoken Script:**  
"This is how Munshi stops dead stock before it enters the shop.

Take our worked example on the left: a ₹50 namkeen pack that sells 6 packs a month, offered on a 'buy 12, get 1 free' scheme. You save ₹50, but you lock **₹600 of working capital for 65 days** — and the shelf life is only 60 days. Munshi evaluates that math automatically and says **SKIP: buy normally instead**.

Overall, every scheme gets one of three verdicts:
- **TAKE** if it clears within `min(shelf_life, 2 × target_cover)` and past sell-through was at least 70%.
- **POOL** if alone it locks cash, but splitting the lot with a nearby Munshi shop in the same area clears it in time — and shop names stay anonymous until both owners confirm.
- **SKIP** otherwise.

Even better, when a shop *does* buy a scheme — whether via the `scheme` command or spotted on a bill photo — Munshi checks actual shelf depletion **14 days later**. If less than **70%** sold through, it automatically flips future schemes on that SKU from `TAKE` to `SKIP`."

---

## Slide 8 — Live Prototype Proof: MA Provision Store (`~40 sec`)
**[POINT TO]** Top 4 real DB stat cards → Left `Orders` screenshot → Right `Ledger` screenshot.

**Spoken Script:**  
"Everything on this slide comes from our live WhatsApp tests with **MA Provision Store** in NR Mohalla, Mysuru — zero mock data.

From two real Start Agency wholesale bills totaling ₹3,517.50 (`₹2,205` and `₹1,312.50`) plus voice shelf checks and udhaar entries, Munshi automatically built an **18-SKU ledger**, learned **14 aliases** and **13 new items**, processed **64 WhatsApp messages** and **97 traced tool calls**, and proposed Tuesday's **₹912 order** well within the **₹5,000 budget**.

On the left screenshot, you can see the full order pipeline — `proposed → edited → owner OK → sent` — with confidence bands on every line item and even our graceful fallback when Meta's 24-hour distributor window isn't open, handing the owner a clean ready-to-forward message. On the right is the live stock ledger sorted by days of cover."

---

## Slide 9 — Network Effect & Festival Forecasting (`~35 sec`)
**[POINT TO]** Left card (`k ≥ 3` privacy & bands) → Right flywheel & festival uplift table.

**Spoken Script:**  
"A single kirana cannot forecast a festival or Day-1 demand on a brand-new item from its own paper alone.

Once **3 or more onboarded shops** exist in the same normalised locality (`locality_key`), Munshi uses their anonymised median velocity to give a brand-new shop Day-1 estimates — without ever exposing an individual shop's numbers.

On top of that, our regional festival calendar automatically applies category uplifts whenever a festival falls inside the next order's cover window — for example, **+80% on namkeen** and **+70% on chocolates** for Deepavali, or **+30% on staples** for Sankranti — always displayed with an explicit low-to-high range so we never pretend false certainty. And in `/admin`, our `Area demand` tab exports this `k ≥ 3` locality demand report as a CSV."

---

## Slide 10 — Business Opportunity & Unit Economics (`~45 sec`)
**[POINT TO]** Top 3 macro numbers → Left Unit Economics table → Right B2B Buyers & Scale Trajectory.

**Spoken Script:**  
"Let's look at the business opportunity behind Munshi.

India has **12 to 13 million kirana stores** driving **85 to 91 percent** of all grocery retail. Taking the problem brief's ₹5,000 to ₹10,000 monthly expiry loss across 12 million stores represents over **₹72,000 crore a year** in preventable expiry waste alone — with **1.4 million** kiranas currently in the active digitization cohort.

Our monetization model is built around one reality: **the kirana owner never pays**. Catching just 20–30% of monthly expiry saves a shop **₹1,000 to ₹3,000 every month**, which is why adoption and retention stick. Meanwhile, because we route heavy bill-vision calls to Claude Opus and lightweight name-matching and Kannada/Hindi translation to 40x cheaper Haiku alongside Sarvam STT, our cost to serve is roughly **₹210 per shop per month (~$2.50)**.

Who pays? Two B2B buyers already spending heavily on General Trade:
1. **Regional distributors**, who get clean pre-approved WhatsApp orders, fewer expired returns, and beat-level demand visibility; and
2. **FMCG brands and stockists**, who pay for real-time locality SKU velocity and festival uplift intelligence instead of dumping blind `12+1` schemes.

At an illustrative **₹300/shop/month** blended B2B ARPU — growing from 30% to 70% gross margin as prompt caching kicks in — 100 shops give ₹3.6L ARR, 1,000 shops give ₹36L ARR, and reaching just **1% of India's 1.4 million digitizing kiranas (14,000 shops)** builds a **₹5 crore ARR** wedge while saving kiranas **₹16.8 to ₹50.4 crore a year**."

---

## Slide 11 — Execution & Roadmap to Grand Finale (`~35 sec`)
**[POINT TO]** Built & Verified box + Agent Trace screenshot on left → Roadmap milestones on right.

**Spoken Script:**  
"To summarize where we stand today: Munshi is a complete, working, deployable WhatsApp system — not a wireframe. We have **90 automated unit tests passing** across rules, the agent loop, scheduler, worker, Twilio, and live-day regressions, plus a Docker deployment blueprint for Render and our 7-tab `/admin` operator console whose live Agent Trace you see at bottom left.

Between today's mentoring round and the **December 13 prototype freeze** and **December 27 Grand Finale at Bangalore Palace**, our goal is pure field execution: running **2 to 5 real kiranas** in Mysuru/Bengaluru through Day 1 to Day 7 on WhatsApp to measure our three core KPIs — actual rupees of expiring stock caught, top-20 stockouts avoided, and order approval time under 3 minutes — and then scaling to 10 shops on one distributor beat in 30 days and 100 shops in 90 days."

---

## Slide 12 — Live Demo & Questions for Mentor (`~25 sec + Demo`)
**[POINT TO]** Left 4-step demo list → Right 4 mentor questions.

**Spoken Script:**  
"Let's switch over to WhatsApp and our live operator console right now so you can watch Munshi read a bill photo, process a voice shelf check, refuse a bad scheme, and gate an order behind my OK in real time.

Right after the demo, we'd love your mentoring feedback on these four points so we can integrate your guidance into our field pilot and our final Grand Finale deck:
1. **Pilot beat access:** What would help convince a local distributor to let us test across 3–5 shops on one beat before December 27?
2. **First paying B2B buyer:** Should our 90-day commercial pitch target local wholesale distributors first for return reduction, or FMCG area managers for beat planning?
3. **Onboarding friction:** Is our 3-questions/day cap right for Week 1, or should Day 1 allow a slightly faster voice batch confirmation?
4. **Finale narrative:** For the Tech4Bharat / GAVS judges, should we lead primarily with shop-level rupees saved on expiry, or the `k ≥ 3` locality demand-intelligence moat?

Let's run the live demo!"

---

## Quick Live Demo & Mentor Q&A Cheat-Sheet

### 3-Minute Live Demo Sequence (WhatsApp + `/admin`)
1. **Open `http://localhost:8000/admin`** (side-by-side with WhatsApp Web / phone mirror).
2. **Bill Photo:** Send a distributor bill photo on WhatsApp → show `/admin` **Conversation** + **Agent Trace** (`parse_bill` → `normalise_item` → `update_stock` → `score_expiry`).
3. **Voice Note (or Text):** Send voice `"Maggi khatam, Parle-G do bache"` → show Sarvam transcript in **Conversation** + `speech_to_text` trace.
4. **Scheme + Expiry + Order + OK Gate:**
   - Send `scheme namkeen 12+1` → show `SKIP` verdict (`₹600 locked for 65 days`).
   - Send `expiry juice 25 dec` → show instant batch update & risk warning.
   - Send `order` → show greedy cash-capped proposal with **OK / Edit** buttons.
   - Tap **OK** → show **Orders** tab moving to `approved → sent` and `approval_text` logged.

### Likely Mentor Questions & Crisp Answers
- **Q: What if thermal bills don't print expiry dates (like Start Agency's bill)?**  
  **A:** "Formal GST invoices from FMCG stockists often print `MM/YY` expiry, which `parse_bill` reads automatically. When an informal slip omits expiry on a short/medium shelf-life SKU (`≤180d`), Munshi falls back to `received_on + shelf_life_days` (clearly tagged as *estimated*) whenever stock sits past its cover window, and owners can also text or speak dates anytime like `'expiry juice 25 dec'`."
- **Q: What if the owner doesn't want to forward every customer UPI SMS?**  
  **A:** "UPI SMS forwarding is 100% optional — bills + shelf counts already compute velocity and orders. When forwarded, we keep only the rupee amount (never payer names) to top up tracked galla cash."
- **Q: How do you ensure Claude doesn't hallucinate stock numbers or order amounts?**  
  **A:** "Claude never touches arithmetic. It only extracts structured JSON from photos and normalises messy Kannada/Hindi phrases. Every calculation in `rules.py` and `ledger.py` is deterministic Python verified by 90 unit tests."
- **Q: What if Munshi gets an item name wrong?**  
  **A:** "Any match below `0.8` confidence is never written to the ledger — Munshi asks one yes/no question, and a `yes` permanently saves it to that shop's alias memory. Owners can also type `'GD CSHW 100G is Good Day 100g'` to merge items anytime."
