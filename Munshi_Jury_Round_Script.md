# Munshi — Spoken Jury Round Script (Natural, Short & Ready to Read)

**Team Degen** · Mohammed Amees & Girish Kumara M · **#7 Rural FMCG & Logistics**  
**Timing:** **~4 min** Intro PPT → **~5:40 min** Live Demo → **20s** Close → **5 min** Q&A

---

## Quick Setup (When `#5` & `#6` Are Up)
- Wake & log in privately: `https://munshi-oqyk.onrender.com/admin`
- Pre-onboard `+1 555 150 7484`: `Hi` → `1` → `MA Provision Store` → **`Kuvempunagar, Mysuru`** → `Start Agency` → **`Tuesday`** → `5000`
- Keep **`C:\vvce\Projects\RV\Demo_Bills\1.jpg`** unused until live demo
- Keep ready to paste: `scheme haldiram bhujia 12+1` | `expiry aashirvaad atta 25 dec` | `order`
- Backup video: `https://youtu.be/SruHyjQaIV8` · Do Not Disturb **ON**

---

## Part 1 — Intro Slides (`0:00 – 4:00`)

### Slide 1 · Cover (`0:00 – 0:20`)
> "Hi everyone, I'm Mohammed — and this is Girish. We're Team Degen.  
> We built **Munshi** — think of it as the clerk every kirana used to have, living right inside WhatsApp. No new app, no typing sales.  
> We'll take about four minutes to set the context, and then spend the rest of our time running it live."

### Slide 2 · Problem (`0:20 – 0:55`)
> "Every kirana ties up 15 to 20 percent of its cash in dead stock, and loses 5 to 10 thousand rupees a month to expiry.  
> Our key realization was simple: dead stock isn't a memory problem — it's a **cash-allocation problem**. Two things trap a shop's money: *'buy 12, get 1 free'* schemes that look cheap until items expire, and customer **udhaar** stuck in the khata.  
> Normal POS apps die in three days because nobody will type every five-rupee biscuit sale. Munshi works with zero manual entry."

### Slide 3 · Architecture (`0:55 – 1:45`)
> "Here's how it works — a seven-step agent loop: observe, normalise, reason, propose, wait for owner OK, act, and learn.  
> We follow one strict rule: **zero LLM math.** Claude Opus reads messy bill photos into JSON, Sarvam AI hears Kannada, Hindi, and Hinglish voice notes, and cheaper Claude Haiku matches item names and translates. But every single rupee, budget, and expiry calculation happens in pure Python.  
> And there's a hard safety gate in code: `send_order()` literally throws an error if the owner hasn't tapped OK within 48 hours. Plus 1% bill checks, duplicate-photo protection, max three questions a day, and `k ≥ 3` shop privacy."

### Slide 4 · Decision Engine (`1:45 – 2:30`)
> "Four simple Python rules run the whole shop: velocity from bills plus voice counts with honest confidence bands; a real cash budget that factors in UPI and age-weighted udhaar; a margin allocator that adjusts for upcoming festivals — keep an eye on our live demo, because **Christmas is five days away** — and FIFO batch expiry tracking with an estimated fallback when bills miss dates.  
> On the right is the exact trap we'll test live: Haldiram's 12+1 saves ₹50, but locks ₹600 for 87 days on a 60-day shelf life. So Munshi says **SKIP** — and learns automatically if a scheme doesn't sell through in 14 days."

### Slide 5 · Dial (a16z speedrun) Validation (`2:30 – 3:15`)
> "Quick story before business numbers. Omri, the Co-Founder and CTO of **Dial** — backed by a16z speedrun — actually found our repo and emailed us.  
> He loved the cash-allocation framing, and gave us one sharp idea: if a 7 AM WhatsApp order sits unread till 9:30, **a notification waits, a call interrupts.**  
> So we built it on `feat/dial-integration` — checking read receipts across Meta and Dial, then placing a short AI voice call to my phone only if the owner missed it.  
> When we showed him, he replied *'Love what you built with Dial'* and looped in his CEO, Gal Dayan, who called the read-receipt check exactly the right pattern and offered a pilot bonus. For the Finale we're keeping it lean — Meta WhatsApp at ₹0 and Dial voice at $3 a month."

### Slide 6 · Business Model (`3:15 – 3:50`)
> "And the business model is straightforward: **the kirana pays zero, forever.**  
> Saving 20 to 30 percent of monthly expiry puts ₹1,000 to ₹3,000 back in their pocket. Our cost to serve stays around **₹210 a month** because Opus only reads weekly bills and cheap Haiku handles daily text.  
> Instead, distributors and FMCG brands pay around **₹300 per shop a month** for clean pre-approved orders, fewer expired returns, and `k ≥ 3` beat demand data — getting us to **₹5 crore ARR** at just one percent of digitizing kiranas. Everything you'll see next is tested on real Mysuru bills with 91+ passing unit tests."

### Slide 7 · Transition (`3:50 – 4:00`)
> "Alright, enough slides — let's run Munshi live on WhatsApp and our deployed Render console."  
> *(Switch screen share to Split Screen: WhatsApp Web Left | `/admin` Right.)*

---

## Part 2 — Live Demo (`4:00 – 9:40`)

### 1. Seeded Shop Tour (`4:00 – 4:35`) — Click **`Sri Lakshmi Stores`**
> "First, here's a quick look at what a shop looks like three weeks in — **Sri Lakshmi Stores**. You get live velocity and cover days in Ledger, expiry rescue alerts in Expiry, and anonymised demand across three Kuvempunagar shops in Area demand.  
> Now let's switch to a fresh shop — **MA Provision Store** — and run everything live."

### 2. Real Bill Photo (`4:35 – 5:45`) — **`MA Provision Store`** → **`Agent trace`** → Drag **`1.jpg`**
> "Say a delivery arrives. The owner just snaps the wholesale bill on WhatsApp — this is a real ₹2,205 Start Agency slip from Mysuru with discounts and GST.  
> While Claude reads it, Munshi checks the math within one percent, hashes the photo so duplicates never double-count, and logs every new item automatically.  
> *(Wait for reply; tap `Yes` if prompted.)*  
> There it is — all eight items extracted, and notice it only asks one question and queues the rest because we cap it at three a day. Over on the right in Agent Trace, you can audit every tool call."

### 3. Voice Shelf Check (`5:45 – 6:40`) — Hold mic **0.5s**: **`"Maggi noodles khatam ... Parle G, two packs left"`**
> "Next, walking the shelf — no typing, just a quick voice note in Hinglish, Kannada, or English.  
> Sarvam AI transcribes it using this shop's own item keyterms, our clause splitter keeps currency numbers safe, and Munshi updates the ledger directly.  
> *(Tap `Yes` if asked → Refresh → click `Ledger`.)*  
> You can see Parle-G drop straight to two left, pulling velocity from the three nearby shops."

### 4. Scheme Trap & Expiry (`6:40 – 7:45`)
> *(Send: `scheme haldiram bhujia 12+1`)*  
> "Now suppose the salesman pitches 12+1 free on Haldiram's Bhujia. Watch that reply — instant deterministic **SKIP**. ₹600 locked for 87 days on a 60-day shelf life.  
> *(Send: `expiry aashirvaad atta 25 dec` → Refresh → click `Expiry`.)*  
> And because thermal bills often skip expiry dates, owners can just text a date like this — and right away Munshi flags five days left and logs a bundle alert in the Expiry tab."

### 5. Order + Christmas Uplift + OK Gate (`7:45 – 8:55`) — Open **`Orders`** tab
> *(Send: `order`)*  
> "Now when I ask for the weekly order — normally sent at 7 AM on salesman day — look at that line: **Christmas on 25 Dec: +35%**, with a 15 to 55 percent range. Nobody reminded it about Christmas; since today is December 20, Munshi automatically boosted biscuits alongside nearby shop velocity.  
> And notice nothing has been ordered yet. Only when I tap **OK, send**...  
> *(Tap `OK, send ✅` → Refresh `Orders` tab.)*  
> ...it turns green, logs the owner's approval, and prepares a clean order to forward."

### 6. Area Demand CSV (`8:55 – 9:40` — **Jump here immediately at the 9-min warning!**)
> *(Click `Area demand` → hover `Area demand report (CSV)`.)*  
> "Lastly, once three shops share a locality, Munshi generates this anonymised `k ≥ 3` beat demand report. No individual shop is ever exposed — distributors get cleaner truck loads, brands stop dumping bad schemes, and the kirana pays zero."

### Close (`9:40 – 10:00`)
> "So that's Munshi — live today on WhatsApp and Render, tested on real Mysuru bills, zero LLM math, a hard OK gate, and Dial voice nudges ready for our 10-shop pilot. Thank you — happy to take your questions!"

---

## Part 3 — Short Spoken Q&A Answers (`10:00 – 15:00`)

- **How does Munshi know which item sold without a POS?** "Munshi doesn't track individual bills at the counter — we infer sales by mass balance: starting shelf count, plus distributor bill units bought in between, minus the latest voice shelf count, divided by days. When an item hits zero we flag stockout censoring so we don't underestimate demand. Before a shop has three days of its own counts, we fall back to the anonymised median of at least three nearby shops (or 28-day purchases if alone). And UPI alerts only track total cash coming in — never which item sold."
- **Can AI hallucinate or auto-order?** "No — zero LLM math. Python computes every number, bills reconcile within 1%, and `send_order()` throws an `ApprovalRequired` error unless the owner tapped OK in the last 48 hours."
- **Why would distributors cooperate?** "Because dead stock comes back as expired returns and unpaid dues. Distributors prefer clean pre-approved fast-mover orders and weekly beat-level demand."
- **Cost at ₹210/mo:** "Opus only reads weekly bill photos — around 40 a month. Daily text and translations run on 40× cheaper Haiku plus Sarvam STT. Kiranas pay zero; B2B buyers pay ₹300 a month."
- **Privacy & cold start:** "New shops inherit anonymised median rates only when 3+ shops share a locality. UPI alerts drop payer names completely, and scheme pooling only shares names after both owners say yes."
- **What if owner misses the 7 AM order?** "On our `feat/dial-integration` branch, Munshi checks Meta and Dial read receipts — and only if it's still unread at 9:30 AM, it places a short AI voice call nudging them to reply OK."
- **Scaling past Meta's 5-number limit / SQLite:** "Meta verification works post-entity with ₹0 replies, or Dial skips that wait for pilots. SQLite WAL handles 100+ shops cleanly, and our 17-table schema moves straight to Postgres when we scale."
- **Why not Khatabook or Udaan?** "Khatabook tracks debt, not expiry or velocity. Udaan sells its own inventory, so it can't objectively say skip a scheme. We're an independent clerk on the owner's side."
- **If demo glitches:** Voice misheard → *"Great proof it won't guess when unsure!"* then type `parle-g 2 left` · Duplicate bill → use `2.jpg` · Network drop → switch to `youtu.be/SruHyjQaIV8` or **Slide 8 Appendix**.
