# Canonical 30-Pair Message Review (`T01`–`T30`)

Inspected directly from `submission.jsonl` and `scripts/evaluate_canonical.py` under controlled simulated time `2026-04-26T10:30:00Z`.

---

## Summary Table

| ID | Category | Merchant | Trigger (`kind`) | Customer | `send_as` | CTA | Stage A Eligibility |
|---|---|---|---|---|---|---|---|
| `T01` | `restaurants` | `m_006_southindiancafe_restaurant_bangalore` | `active_planning_intent` | `None` | `vera` | `open_ended` | Eligible |
| `T02` | `gyms` | `m_008_zenyoga_gym_chennai` | `active_planning_intent` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T03` | `salons` | `m_019_karim_salon_lucknow` | `appointment_tomorrow` | `c_075_aditya...` | `merchant_on_behalf` | `binary_confirm_cancel` | Blocked (`consent_scope_mismatch`) |
| `T04` | `salons` | `m_020_renu_salon_lucknow` | `appointment_tomorrow` | `c_080_riya...` | `merchant_on_behalf` | `binary_confirm_cancel` | Blocked (`consent_scope_mismatch`) |
| `T05` | `pharmacies` | `m_009_apollo_pharmacy_jaipur` | `category_seasonal` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T06` | `dentists` | `m_001_drmeera_dentist_delhi` | `cde_opportunity` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T07` | `pharmacies` | `m_009_apollo_pharmacy_jaipur` | `chronic_refill_due` | `c_013_grandfather...` | `merchant_on_behalf` | `binary_confirm_cancel` | Eligible |
| `T08` | `dentists` | `m_011_dr_sameer_dentist_bangalore` | `chronic_refill_due` | `c_044_vivaan...` | `merchant_on_behalf` | `binary_confirm_cancel` | Blocked (`consent_scope_mismatch`) |
| `T09` | `dentists` | `m_001_drmeera_dentist_delhi` | `competitor_opened` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T10` | `restaurants` | `m_006_southindiancafe_restaurant_bangalore` | `competitor_opened` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T11` | `salons` | `m_003_studio11_salon_hyderabad` | `curious_ask_due` | `None` | `vera` | `open_ended` | Eligible |
| `T12` | `restaurants` | `m_006_southindiancafe_restaurant_bangalore` | `curious_ask_due` | `None` | `vera` | `open_ended` | Eligible |
| `T13` | `gyms` | `m_007_powerhouse_gym_bangalore` | `customer_lapsed_hard` | `c_010_rashmi...` | `merchant_on_behalf` | `binary_yes_no` | Eligible |
| `T14` | `dentists` | `m_014_dr_asha_dentist_chandigarh` | `customer_lapsed_soft` | `c_055_reyansh...` | `merchant_on_behalf` | `binary_yes_no` | Blocked (`customer_churned`) |
| `T15` | `pharmacies` | `m_049_komal_pharmacie_lucknow` | `customer_lapsed_soft` | `c_193_reyansh...` | `merchant_on_behalf` | `binary_yes_no` | Blocked (`customer_not_lapsed`) |
| `T16` | `salons` | `m_004_glamour_salon_pune` | `dormant_with_vera` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T17` | `restaurants` | `m_029_anand_restaurant_chandigarh` | `dormant_with_vera` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T18` | `salons` | `m_003_studio11_salon_hyderabad` | `festival_upcoming` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T19` | `gyms` | `m_037_pooja_gym_bangalore` | `festival_upcoming` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T20` | `pharmacies` | `m_010_sunrisepharm_pharmacy_lucknow` | `gbp_unverified` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T21` | `restaurants` | `m_005_pizzajunction_restaurant_delhi` | `ipl_match_today` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T22` | `restaurants` | `m_006_southindiancafe_restaurant_bangalore` | `milestone_reached` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T23` | `restaurants` | `m_032_mukesh_restaurant_pune` | `milestone_reached` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T24` | `dentists` | `m_002_bharat_dentist_mumbai` | `perf_dip` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T25` | `salons` | `m_023_sushma_salon_pune` | `perf_dip` | `None` | `vera` | `binary_yes_no` | Blocked (`perf_dip_contradicts_positive_metrics`) |
| `T26` | `gyms` | `m_008_zenyoga_gym_chennai` | `perf_spike` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T27` | `pharmacies` | `m_010_sunrisepharm_pharmacy_lucknow` | `perf_spike` | `None` | `vera` | `binary_yes_no` | Eligible |
| `T28` | `dentists` | `m_001_drmeera_dentist_delhi` | `recall_due` | `c_001_priya...` | `merchant_on_behalf` | `multi_choice_slot` | Eligible |
| `T29` | `gyms` | `m_008_zenyoga_gym_chennai` | `recall_due` | `c_034_diya...` | `merchant_on_behalf` | `binary_yes_no` | Blocked (`consent_scope_mismatch`) |
| `T30` | `dentists` | `m_001_drmeera_dentist_delhi` | `regulation_change` | `None` | `vera` | `binary_yes_no` | Eligible |

---

## Per-Pair Detailed Review

### `T01` — `restaurants` / `m_006` (`Mylari South Indian Cafe`) / `active_planning_intent`
- **Customer**: None | **Send As**: `vera` | **CTA**: `open_ended` | **Suppression Key**: `planning:m_006:corp_thali:2026-W17` | **Eligibility**: Eligible
- **Body**: *"Suresh, here is an editable starter outline for Mylari South Indian Cafe's corporate bulk thali package in Indiranagar anchored to your 'Weekday Lunch Thali @ ₹149' (building on your 12,400 monthly views):\n1) Pre-order cutoff: day-before ordering for lunch delivery\n2) Tiered office packs: team & floor packs priced off your active menu\n3) Outreach: 3-line WhatsApp + GBP post for Indiranagar offices\nReply with your preferred pack prices or say CONFIRM and I'll draft the GBP post + office WhatsApp copy."*
- **Rationale**: Immediate editable draft for `active_planning_intent` (`corporate bulk thali package`) instead of re-qualifying.
- **Facts Used**: `owner_first_name="Suresh"`, `name="Mylari South Indian Cafe"`, `locality="Indiranagar"`, active offer `"Weekday Lunch Thali @ ₹149"`, `views=12,400`, `intent_topic="corporate_bulk_thali_package"`.
- **Weaknesses / Improvements**: Phase 2 removed earlier ungrounded `"5pm prior day"` and `"10+ and 25+"` tiers, replacing them with grounded `12,400` views and active thali pricing.

### `T02` — `gyms` / `m_008` (`Zen Yoga Studio`) / `active_planning_intent`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `planning:m_008:kids_yoga:2026-W17` | **Eligibility**: Eligible
- **Body**: *"Padma, here is an editable launch draft for Zen Yoga Studio's kids yoga summer camp (building on your 95-member base):\n1) Cadence: 3 sessions/week (4-week batch) in morning or weekend slots\n2) Launch channels: 1 GBP post for Mylapore parents + 1 member-referral WhatsApp\n3) First-step offer: First Month @ ₹499\nWant me to draft the GBP post and parent WhatsApp invite with your final fee & timings?"*
- **Rationale**: Immediate editable draft for `active_planning_intent` (`kids yoga summer camp`) instead of re-qualifying.
- **Facts Used**: `owner_first_name="Padma"`, `name="Zen Yoga Studio"`, `locality="Mylapore"`, `total_active_members=95`, active offer `"First Month @ ₹499"`, `intent_topic="kids_yoga_summer_camp"`.
- **Weaknesses / Improvements**: Strong, actionable, zero re-qualification; future enhancement could dynamically reference `conversation_history` `"₹2,499"` proposal if already discussed.

### `T03` — `salons` / `m_019` (`Karim's Salon`) / `appointment_tomorrow`
- **Customer**: `c_075_aditya` (`en`, `state="lapsed_hard"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_confirm_cancel` | **Suppression Key**: `appointment_tomorrow:m_019_karim_salon_lucknow:gen_76` | **Eligibility**: **Blocked (`consent_scope_mismatch:appointment_tomorrow`)**
- **Body**: *"Hi Aditya, Karim from Karim's Salon here — quick reminder for your scheduled visit tomorrow. Reply CONFIRM to keep your slot, or let us know if you need to reschedule."*
- **Rationale**: Consented appointment reminder using supplied appointment slot.
- **Facts Used**: `customer.name="Aditya"`, `owner_first_name="Karim"`, `merchant.name="Karim's Salon"`.
- **Weaknesses / Improvements**: Trigger payload is `placeholder=True` (no actual slot time) and customer lacks `appointment_reminders` scope; live `/v1/tick` properly blocks sending.

### `T04` — `salons` / `m_020` (`Beauty Lounge by Renu`) / `appointment_tomorrow`
- **Customer**: `c_080_riya` (`hi-en mix`, `state="active"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_confirm_cancel` | **Suppression Key**: `appointment_tomorrow:m_020_renu_salon_lucknow:gen_77` | **Eligibility**: **Blocked (`consent_scope_mismatch:appointment_tomorrow`)**
- **Body**: *"Namaste Riya, Renu from Beauty Lounge by Renu here — reminder ki aapka appointment kal scheduled hai. Confirm karne ke liye CONFIRM reply karein, ya reschedule ke liye time batayein."*
- **Rationale**: Consented appointment reminder using supplied appointment slot.
- **Facts Used**: `customer.name="Riya"`, `language_pref="hi-en mix"`, `owner_first_name="Renu"`, `merchant.name="Beauty Lounge by Renu"`.
- **Weaknesses / Improvements**: Fixed earlier awkward `"aapka your scheduled visit"` Hinglish phrasing; properly blocked in live `/v1/tick` due to missing slot time & `appointment_reminders` consent.

### `T05` — `pharmacies` / `m_009` (`Apollo Health Plus Pharmacy`) / `category_seasonal`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `season:summer:m_009:2026` | **Eligibility**: Eligible
- **Body**: *"Ramesh, summer 2026 demand shift for Apollo Health Plus Pharmacy in Malviya Nagar, Jaipur: ORS +40, sunscreen +38, antifungal +45. Move ORS + sunscreen to counter visibility; cold/cough to back shelf. Active offer: Free Home Delivery > ₹499. Want me to draft a seasonal GBP update highlighting your in-demand items?"*
- **Rationale**: Seasonal category demand shift paired with digest actionable and active merchant offer.
- **Facts Used**: `owner_first_name="Ramesh"`, `locality="Malviya Nagar"`, `city="Jaipur"`, `trends`, `digest.d_2026W17_summer_demand.actionable`, active offer `"Free Home Delivery > ₹499"`.
- **Weaknesses / Improvements**: Could clarify `+40%` from corroborated digest summary (`"up 40%"`) on ORS. Otherwise crisp and utility-first.

### `T06` — `dentists` / `m_001` (`Dr. Meera's Dental Clinic`) / `cde_opportunity`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `cde:dentists:2026-05-02` | **Eligibility**: Eligible
- **Body**: *"Dr. Meera, upcoming session from IDA Delhi chapter calendar on 2 May 2026: IDA Delhi: Digital impressions — 2026 state of the art (2 CDE credits). Speaker: Dr. R. Mehta. Covers Primescan 2, Trios 5, and CAD/CAM workflow ROI for solo practices. Free for IDA members; ₹500 for non-members. Want me to share the session notes and set a calendar reminder?"*
- **Rationale**: CDE opportunity from IDA Delhi chapter calendar matched to merchant category `dentists`.
- **Facts Used**: `owner_first_name="Meera"` -> `"Dr. Meera"`, `digest.d_2026W17_ida_webinar` (`date`, `credits=2`, `summary`, `actionable`).
- **Weaknesses / Improvements**: Phase 2 fixed duplicate `"IDA Delhi"` prefix logic (`src_prefix` matched `"IDA Delhi chapter"` vs `"IDA Delhi:"` — can strip `" chapter"` when deduping in future polish) and surfaced exact `₹500` non-member fee.

### `T07` — `pharmacies` / `m_009` (`Apollo Health Plus Pharmacy`) / `chronic_refill_due`
- **Customer**: `c_013_grandfather` (`Mr. Sharma`, `hi`, `whatsapp_via_son`, `consent.scope=["refill_reminders", "delivery_notifications", "recall_alerts"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_confirm_cancel` | **Suppression Key**: `refill:c_013_grandfather_for_m009:2026-04` | **Eligibility**: Eligible
- **Body**: *"Namaste — Apollo Health Plus Pharmacy se (Malviya Nagar) — aapki regular medicines (metformin, atorvastatin, telmisartan) ka stock 28 Apr 2026 ko khatam hone wala hai. Home delivery to your saved address is ready. (Senior Citizen 15% OFF) Same prescription pack prepare karne ke liye CONFIRM reply karein, ya koi badlav ho to batayein."*
- **Rationale**: Consented chronic refill reminder naming exact molecules (`metformin, atorvastatin, telmisartan`) and due date.
- **Facts Used**: `senior_citizen=True` + `whatsapp_via_son` -> `"Namaste"` salutation, `molecule_list`, `stock_runs_out_iso="2026-04-28T00:00:00+05:30"` -> `28 Apr 2026`, `delivery_address_saved=True`, active offer `"Senior Citizen 15% OFF"`.
- **Weaknesses / Improvements**: Phase 2 fixed UTC-shift bug (`27 Apr` -> `28 Apr 2026`) and replaced `"dispatch"` with `"prepare"` to avoid implying unconfirmed dispatch. Could include `Sharma ji` in salutation for warmer personalization.

### `T08` — `dentists` / `m_011` (`Bright Smile Dental`) / `chronic_refill_due`
- **Customer**: `c_044_vivaan` (`en`, `state="new"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_confirm_cancel` | **Suppression Key**: `chronic_refill_due:m_011_dr_sameer_dentist_bangalore:gen_81` | **Eligibility**: **Blocked (`consent_scope_mismatch:chronic_refill_due`)**
- **Body**: *"Hi Vivaan, Bright Smile Dental here (Indiranagar) — your refill for regular prescription medicines is due soon. Reply CONFIRM to prepare your refill request, or let us know if your prescription changed."*
- **Rationale**: Refill check-in template when no specific molecule list was supplied.
- **Facts Used**: `customer.name="Vivaan"`, `merchant.name="Bright Smile Dental"`, `locality="Indiranagar"`.
- **Weaknesses / Improvements**: Generated data paired a dentist with `chronic_refill_due` and promo-only consent; Stage A blocks it in `/v1/tick` and Phase 2 corrected the rationale to no longer claim exact molecules.

### `T09` — `dentists` / `m_001` (`Dr. Meera's Dental Clinic`) / `competitor_opened`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `competitor:m_001:smile_studio` | **Eligibility**: Eligible
- **Body**: *"Dr. Meera, local competition alert: Smile Studio opened (1.3 km away) in Lajpat Nagar (opened 8 Apr 2026) running 'Dental Cleaning @ ₹199'. Your 'Dental Cleaning @ ₹299' is already active (your CTR is 2.1% vs 3% category avg). Refreshing your Google posts and highlighting your differentiator helps retain local searchers. Want me to draft a positioning post for Dr. Meera's Dental Clinic?"*
- **Rationale**: Grounded competitor alert without attributing unverified causal drops.
- **Facts Used**: `competitor_name="Smile Studio"`, `distance_km=1.3`, `opened_date="2026-04-08"`, `their_offer="Dental Cleaning @ ₹199"`, active offer `"Dental Cleaning @ ₹299"`, `ctr=0.021`, `peer_stats.avg_ctr=0.030`, `locality="Lajpat Nagar"`.
- **Weaknesses / Improvements**: Fixed capitalization and date formatting; strong clinical-peer comparison without blaming competitor for CTR.

### `T10` — `restaurants` / `m_006` (`Mylari South Indian Cafe`) / `competitor_opened`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `competitor_opened:m_006_southindiancafe_restaurant_bangalore:gen_56` | **Eligibility**: Eligible
- **Body**: *"Suresh, local competition in Indiranagar is shifting. Your 'Weekday Lunch Thali @ ₹149' is already active (your CTR is 3.2% vs 2.5% category avg). Refreshing your Google posts and highlighting your differentiator helps retain local searchers. Want me to draft a positioning post for Mylari South Indian Cafe?"*
- **Rationale**: Grounded competitor alert without attributing unverified causal drops.
- **Facts Used**: `owner_first_name="Suresh"`, `locality="Indiranagar"`, active offer `"Weekday Lunch Thali @ ₹149"`, `ctr=0.032`, `peer_stats.avg_ctr=0.025`.
- **Weaknesses / Improvements**: Placeholder trigger lacks competitor name, so message safely avoids inventing a competitor while anchoring on real CTR advantage (`3.2%` vs `2.5%`).

### `T11` — `salons` / `m_003` (`Studio11 Family Salon`) / `curious_ask_due`
- **Customer**: None | **Send As**: `vera` | **CTA**: `open_ended` | **Suppression Key**: `curious_ask:m_003:2026-W17` | **Eligibility**: Eligible
- **Body**: *"Lakshmi, quick question — which service at Studio11 Family Salon saw the most client requests this week (local searches like 'balayage near me' are trending)? Reply with one line and I'll turn it into a Google post plus a ready-to-send WhatsApp reply for inquiries."*
- **Rationale**: Low-friction curiosity ask offering upfront effort externalization (GBP post + WhatsApp reply draft).
- **Facts Used**: `owner_first_name="Lakshmi"`, `name="Studio11 Family Salon"`, `trend_signals[0].query="balayage near me"`.
- **Weaknesses / Improvements**: Strong; could optionally mention her `Haircut @ ₹99` / `Hair Spa @ ₹499` active offers or `+20%` call growth as an extra personal touch.

### `T12` — `restaurants` / `m_006` (`Mylari South Indian Cafe`) / `curious_ask_due`
- **Customer**: None | **Send As**: `vera` | **CTA**: `open_ended` | **Suppression Key**: `curious_ask_due:m_006_southindiancafe_restaurant_bangalore:gen_96` | **Eligibility**: Eligible
- **Body**: *"Suresh, quick question — which dish or combo at Mylari South Indian Cafe is moving fastest this week (local searches like 'biryani near me' are trending)? Reply with one line and I'll turn it into a Google post plus a ready-to-send WhatsApp reply for inquiries."*
- **Rationale**: Low-friction curiosity ask offering upfront effort externalization (GBP post + WhatsApp reply draft).
- **Facts Used**: `owner_first_name="Suresh"`, `name="Mylari South Indian Cafe"`, `trend_signals[0].query="biryani near me"`.
- **Weaknesses / Improvements**: `'biryani near me'` is category-level trend; for a South Indian cafe (`Weekday Lunch Thali @ ₹149`), picking `trend_signals` overlapping merchant offers (`'weekday lunch thali'`) would improve merchant fit further.

### `T13` — `gyms` / `m_007` (`PowerHouse Fitness`) / `customer_lapsed_hard`
- **Customer**: `c_010_rashmi` (`en`, `state="lapsed_hard"`, `consent.scope=["renewal_reminders", "winback_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_yes_no` | **Suppression Key**: `winback:c_010_rashmi_for_m007` | **Eligibility**: Eligible
- **Body**: *"Hi Rashmi, Karthik from PowerHouse Fitness here — it's been 57 days since your last visit for weight loss, and we'd love to welcome you back at PowerHouse Fitness. Active offer: 3 FREE Trial Classes. Reply YES if you'd like us to share available slots — no pressure."*
- **Rationale**: Consented `customer_lapsed_hard` outreach using customer history and active merchant offer without shaming or pressure.
- **Facts Used**: `customer.name="Rashmi"`, `owner_first_name="Karthik"`, `days_since_last_visit=57`, `previous_focus="weight_loss"`, active offer `"3 FREE Trial Classes"`.
- **Weaknesses / Improvements**: Phase 2 fixed `"3 FREE Trial Classes is"` grammar and capitalization; warm, no-shame, clear binary CTA.

### `T14` — `dentists` / `m_014` (`Asha Dental Care`) / `customer_lapsed_soft`
- **Customer**: `c_055_reyansh` (`en`, `state="churned"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_yes_no` | **Suppression Key**: `customer_lapsed_soft:m_014_dr_asha_dentist_chandigarh:gen_71` | **Eligibility**: **Blocked (`customer_churned`)**
- **Body**: *"Hi Reyansh, Asha Dental Care here — we haven't seen you in a little while, and we'd love to welcome you back at Asha Dental Care. Reply YES if you'd like us to share available slots — no pressure."*
- **Rationale**: Consented `customer_lapsed_soft` outreach using customer history and active merchant offer without shaming or pressure.
- **Facts Used**: `customer.name="Reyansh"`, `merchant.name="Asha Dental Care"`.
- **Weaknesses / Improvements**: Customer is `churned` with `offers=[]` and `services_received=[]` — rightly suppressed by Stage A. Note: rationale mentions "active merchant offer" generically even when `offers=[]` (minor wording polish opportunity).

### `T15` — `pharmacies` / `m_049` (`Daily Care Medicos`) / `customer_lapsed_soft`
- **Customer**: `c_193_reyansh` (`hi-en mix`, `state="active"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_yes_no` | **Suppression Key**: `customer_lapsed_soft:m_049_komal_pharmacie_lucknow:gen_72` | **Eligibility**: **Blocked (`customer_not_lapsed`)**
- **Body**: *"Hi Reyansh, Daily Care Medicos here — we haven't seen you in a little while. Agar aap wapas order/visit karna chahein, to home delivery ya store pickup ke liye reply YES karein."*
- **Rationale**: Consented `customer_lapsed_soft` outreach using customer history and active merchant offer without shaming or pressure.
- **Facts Used**: `customer.name="Reyansh"`, `language_pref="hi-en mix"`, `merchant.name="Daily Care Medicos"`.
- **Weaknesses / Improvements**: Phase 2 replaced pharmacy "appointment slot" with `"home delivery ya store pickup"` AND added `customer_not_lapsed` gate in `eligibility.py` because `c_193` is `state="active"`.

### `T16` — `salons` / `m_004` (`Glamour Lounge Spa & Salon`) / `dormant_with_vera`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `dormant:m_004:30d` | **Eligibility**: Eligible
- **Body**: *"Anjali, it's been 38 days since we last connected (last note: subscription expiry) for Glamour Lounge Spa & Salon. Since your Pro plan paused (38 days ago), calls -30% (7d), views -12% (7d). Also worth noting: 'Walk-in available' tag on GBP boosting calls 23% in metros (magicpin internal, Apr 2026). Want me to draft one quick GBP update for this week?"*
- **Rationale**: Re-engagement check-in bringing fresh category/merchant value rather than an empty bump.
- **Facts Used**: `owner_first_name="Anjali"`, `days_since_last_merchant_message=38`, `last_topic="subscription_expiry"`, `subscription.status="expired"`, `days_since_expiry=38`, `delta_7d`, `digest.d_2026W17_walkin_priority`.
- **Weaknesses / Improvements**: Major Phase 2 upgrade — now connects dormancy directly to her expired Pro plan and `-30%` calls drop plus a verified salon GBP insight.

### `T17` — `restaurants` / `m_029` (`Chai Point Cafe`) / `dormant_with_vera`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `dormant_with_vera:m_029_anand_restaurant_chandigarh:gen_46` | **Eligibility**: Eligible
- **Body**: *"Anand, checking in on your listing for Chai Point Cafe. Quick industry insight: 'Sugar-free dessert' searches +52% YoY across Indian metros (Google Trends Apr 2026). Want me to draft one quick GBP update for this week?"*
- **Rationale**: Re-engagement check-in bringing fresh category/merchant value rather than an empty bump.
- **Facts Used**: `owner_first_name="Anand"`, `name="Chai Point Cafe"`, `digest.d_2026W17_dish_trend` (`+52% YoY`, `Google Trends Apr 2026`).
- **Weaknesses / Improvements**: Clean value-first check-in; could also surface `m_029`'s 30d performance snapshot for deeper merchant fit.

### `T18` — `salons` / `m_003` (`Studio11 Family Salon`) / `festival_upcoming`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `festival:diwali:2026:m_003` | **Eligibility**: Eligible
- **Body**: *"Lakshmi, early calendar check — Diwali is 188 days out (31 Oct 2026), while the current window covers secondary bridal window + summer hair-care surge for Studio11 Family Salon in Kapra, Hyderabad. Active offer: Hair Spa @ ₹499. We can spotlight it in a timely GBP post. Want me to prepare a campaign outline you can review?"*
- **Rationale**: Festival planning grounded in trigger timeline without false urgency, paired with real merchant offer state.
- **Facts Used**: `owner_first_name="Lakshmi"`, `festival="Diwali"`, `days_until=188`, `date="2026-10-31"`, `seasonal_beats` (`Apr-May`), `locality="Kapra"`, `city="Hyderabad"`, active offer `"Hair Spa @ ₹499"`.
- **Weaknesses / Improvements**: Phase 2 eliminated false urgency (`"coming up in 188 days"`) by pivoting to the actual `Apr-May` seasonal beat.

### `T19` — `gyms` / `m_037` (`Bend & Burn`) / `festival_upcoming`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `festival_upcoming:m_037_pooja_gym_bangalore:gen_61` | **Eligibility**: Eligible
- **Body**: *"Pooja, planning ahead for the current seasonal beat (lowest acquisition window — focus on retention, not acquisition) for Bend & Burn in Koramangala, Bangalore. Consider preparing a clear service-price offer like 'First Month @ ₹499'. Want me to prepare a campaign outline you can review?"*
- **Rationale**: Festival planning grounded in trigger timeline without false urgency, paired with real merchant offer state.
- **Facts Used**: `owner_first_name="Pooja"`, `name="Bend & Burn"`, `locality="Koramangala"`, `city="Bangalore"`, `seasonal_beats` (`Apr-Jun`), `offer_catalog` (`"First Month @ ₹499"`).
- **Weaknesses / Improvements**: Phase 2 fixed seasonal beat alignment (`Apr-Jun` instead of `Jan`), though phrasing `"the current seasonal beat (lowest acquisition window...)"` still echoes internal JSON wording slightly.

### `T20` — `pharmacies` / `m_010` (`Sunrise Medicos`) / `gbp_unverified`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `unverified:m_010` | **Eligibility**: Eligible
- **Body**: *"Vikas, Sunrise Medicos in Gomti Nagar still shows as unverified on Google Business Profile — current 30d views are 720 with 14 calls (verified listings often see ~30% more discovery). Verification is available via postcard or phone call. Want me to send the 3-step verification checklist?"*
- **Rationale**: Targets unverified GBP status with merchant's current 30d view/call baseline and verification path.
- **Facts Used**: `owner_first_name="Vikas"`, `name="Sunrise Medicos"`, `locality="Gomti Nagar"`, `verified=False`, `views=720`, `calls=14`, `estimated_uplift_pct=0.30`, `verification_path="postcard_or_phone_call"`.
- **Weaknesses / Improvements**: Concrete, specific, zero hallucination, clear binary CTA.

### `T21` — `restaurants` / `m_005` (`SK Pizza Junction`) / `ipl_match_today`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `ipl:m_005:2026-04-26` | **Eligibility**: Eligible
- **Body**: *"Suresh, heads-up on DC vs MI at Arun Jaitley Stadium today (19:30): weekend IPL matches shift diners to home-watch (-12% dine-in covers across metros; magicpin Apr 2026). Skip a dine-in match promo tonight and instead since 'Buy 1 Pizza Get 1 Free (Tue-Thu)' is midweek-only, consider launching a new weekend delivery special (like 'Match-night Combo @ ₹399 (food + drink)') for tonight's home-watch orders at SK Pizza Junction. Want me to draft a 2-line delivery post ready for tonight?"*
- **Rationale**: IPL match strategy adapts to weekend vs weeknight data and checks offer day-of-week validity.
- **Facts Used**: `owner_first_name="Suresh"`, `match="DC vs MI"`, `venue="Arun Jaitley Stadium"`, `match_time_iso`, `is_weeknight=False`, `digest.d_2026W17_ipl_window`, active offer `"Buy 1 Pizza Get 1 Free (Tue-Thu)"`, catalog idea `"Match-night Combo @ ₹399 (food + drink)"`.
- **Weaknesses / Improvements**: Phase 2 caught and fixed the Tue-Thu vs weekend contradiction and clearly framed the ₹399 combo as a proposed new weekend special.

### `T22` — `restaurants` / `m_006` (`Mylari South Indian Cafe`) / `milestone_reached`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `milestone:m_006:reviews_150` | **Eligibility**: Eligible
- **Body**: *"Suresh, milestone check: Mylari South Indian Cafe in Indiranagar is at 145 reviews — just 5 away from 150. A short thank-you note asking happy recent visitors for a quick Google review can cross the mark cleanly. Want me to draft a 2-line review request?"*
- **Rationale**: Celebrates concrete milestone/volume and proposes a tailored, low-friction next step.
- **Facts Used**: `owner_first_name="Suresh"`, `name="Mylari South Indian Cafe"`, `locality="Indiranagar"`, `value_now=145`, `milestone_value=150`, derived `diff=5`.
- **Weaknesses / Improvements**: Phase 2 replaced `"145 review count"` with `"145 reviews"` and clean locality order.

### `T23` — `restaurants` / `m_032` (`Pizza Spot`) / `milestone_reached`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `milestone_reached:m_032_mukesh_restaurant_pune:gen_41` | **Eligibility**: Eligible
- **Body**: *"Mukesh, milestone check: Pizza Spot in Aundh logged 787 views, 5 calls, CTR 5.3% vs category avg 2.5% over the last 30 days. Adding a clear hook like 'Match-night Combo @ ₹399 (food + drink)' can lift calls from your existing views. Want me to draft a GBP post?"*
- **Rationale**: Celebrates concrete milestone/volume and proposes a tailored, low-friction next step.
- **Facts Used**: `owner_first_name="Mukesh"`, `name="Pizza Spot"`, `locality="Aundh"`, `views=787`, `calls=5`, `ctr=0.053`, `peer_stats.avg_ctr=0.025`, catalog suggestion `"Match-night Combo @ ₹399 (food + drink)"`.
- **Weaknesses / Improvements**: Phase 2 replaced generic review-ask boilerplate and `"Weekday Lunch Thali"` mismatch with pizza-appropriate combo suggestion and CTR comparison.

### `T24` — `dentists` / `m_002` (`Bharat Dental Care`) / `perf_dip`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `perf_dip:m_002_bharat_dentist_mumbai:calls:2026-W17` | **Eligibility**: Eligible
- **Body**: *"Dr. Bharat, flagging a dip at Bharat Dental Care in Andheri West: calls dropped 50% over 7d (vs 12 category avg); 30d total: 980 views, 4 calls, CTR 1.8% vs category avg 3%. Your GBP listing is still unverified, which limits local search visibility. Also noting your Pro plan has 12 days remaining. Want me to draft a recovery GBP update to help bring inquiries back?"*
- **Rationale**: Performance dip grounded in `calls dropped 50% over 7d (vs 12 category avg)` and merchant listing state.
- **Facts Used**: `owner_first_name="Bharat"`, `locality="Andheri West"`, `delta_pct=-0.50`, `vs_baseline=12` (`peer_stats.avg_calls_30d=12`), `views=980`, `calls=4`, `ctr=0.018`, `avg_ctr=0.030`, `verified=False`, `days_remaining=12`.
- **Weaknesses / Improvements**: Phase 2 cleaned punctuation, clarified `12 category avg`, and surfaced the urgent 12-day renewal window.

### `T25` — `salons` / `m_023` (`The Beauty Bar`) / `perf_dip`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `perf_dip:m_023_sushma_salon_pune:gen_31` | **Eligibility**: **Blocked (`perf_dip_contradicts_positive_metrics`)**
- **Body**: *"Sushma, performance check for The Beauty Bar in Baner: calls +2% (7d), views +8% (7d); 30d total: 2,547 views, 22 calls, CTR 5.8% vs category avg 4%. Adding a clear service-price hook like 'Haircut @ ₹99' can lift conversion. Want me to draft a fresh GBP update to convert more of those views into calls?"*
- **Rationale**: Performance check grounded honestly in non-negative 7d deltas (`calls +2% (7d), views +8% (7d)`) without mislabeling as a dip.
- **Facts Used**: `owner_first_name="Sushma"`, `name="The Beauty Bar"`, `locality="Baner"`, `delta_7d`, `views=2,547`, `calls=22`, `ctr=0.058`, `avg_ctr=0.040`, `offer_catalog` (`"Haircut @ ₹99"`).
- **Weaknesses / Improvements**: Phase 2 fixed contradictory `"flagging a dip"` wording in pure `compose()`, while Stage A properly suppresses `T25` in `/v1/tick`.

### `T26` — `gyms` / `m_008` (`Zen Yoga Studio`) / `perf_spike`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `perf_spike:m_008:calls:2026-W17` | **Eligibility**: Eligible
- **Body**: *"Padma, strong momentum at Zen Yoga Studio in Mylapore: calls up +15% (7d) — likely driven by kids yoga post; 30d: 880 views, 18 calls, CTR 6.2% vs category avg 4.5%. Active offer: First Month @ ₹499. Want me to draft a follow-up Google post to build on this?"*
- **Rationale**: Performance update (`calls up +15% (7d)`) leveraged for a grounded GBP follow-up draft.
- **Facts Used**: `owner_first_name="Padma"`, `locality="Mylapore"`, `delta_pct=0.15`, `likely_driver="kids_yoga_post"`, `views=880`, `calls=18`, `ctr=0.062`, `avg_ctr=0.045`, active offer `"First Month @ ₹499"`.
- **Weaknesses / Improvements**: Phase 2 replaced `"publish"` with `"draft"` to avoid unconfirmed execution claims.

### `T27` — `pharmacies` / `m_010` (`Sunrise Medicos`) / `perf_spike`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `perf_spike:m_010_sunrisepharm_pharmacy_lucknow:gen_36` | **Eligibility**: Eligible
- **Body**: *"Vikas, strong momentum at Sunrise Medicos in Gomti Nagar: calls +5% (7d), views +2% (7d); 30d: 720 views, 14 calls, CTR 4.1% vs category avg 3.8%. Want me to draft a follow-up Google post to build on this?"*
- **Rationale**: Performance update (`calls +5% (7d), views +2% (7d)`) leveraged for a grounded GBP follow-up draft.
- **Facts Used**: `owner_first_name="Vikas"`, `name="Sunrise Medicos"`, `locality="Gomti Nagar"`, `delta_7d`, `views=720`, `calls=14`, `ctr=0.041`, `avg_ctr=0.038`.
- **Weaknesses / Improvements**: Accurate, grounded; could additionally note `verified=False` as next growth unlock for `m_010`.

### `T28` — `dentists` / `m_001` (`Dr. Meera's Dental Clinic`) / `recall_due`
- **Customer**: `c_001_priya` (`hi-en mix`, `state="lapsed_soft"`, `weekday_evening`, `consent.scope=["recall_reminders", "appointment_reminders"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `multi_choice_slot` | **Suppression Key**: `recall:c_001_priya_for_m001:6mo` | **Eligibility**: Eligible
- **Body**: *"Hi Priya, Dr. Meera's Dental Clinic here — aapka 6 month cleaning recall due hai (last visit: 12 May 2026). Dental Cleaning @ ₹299 abhi available hai. Available slots: Wed 5 Nov, 6pm ya Thu 6 Nov, 5pm. Reply 1 for Wed 5 Nov, 6pm, 2 for Thu 6 Nov, 5pm, ya apna convenient time batayein."*
- **Rationale**: Customer-facing recall reminder sent as `merchant_on_behalf` honoring `hi-en mix` and real slots/offers.
- **Facts Used**: `customer.name="Priya"`, `language_pref="hi-en mix"`, `service_due="6_month_cleaning"`, `last_service_date="2026-05-12"`, active offer `"Dental Cleaning @ ₹299"`, real `available_slots` (`Wed 5 Nov, 6pm`, `Thu 6 Nov, 5pm`).
- **Weaknesses / Improvements**: Very strong — authentic Hinglish, real slots, exact active price, clean multi-choice fallback CTA.

### `T29` — `gyms` / `m_008` (`Zen Yoga Studio`) / `recall_due`
- **Customer**: `c_034_diya` (`en`, `state="lapsed_soft"`, `consent.scope=["promotional_offers"]`) | **Send As**: `merchant_on_behalf` | **CTA**: `binary_yes_no` | **Suppression Key**: `recall_due:m_008_zenyoga_gym_chennai:gen_66` | **Eligibility**: **Blocked (`consent_scope_mismatch:recall_due`)**
- **Body**: *"Hi Diya, Padma from Zen Yoga Studio here — your fitness check-in is due (last visit: 1 Apr 2026). First Month @ ₹499 is available. Would you like us to share open times?"*
- **Rationale**: Customer-facing recall reminder sent as `merchant_on_behalf` honoring `en` and real slots/offers.
- **Facts Used**: `customer.name="Diya"`, `owner_first_name="Padma"`, `last_visit="2026-04-01"`, active offer `"First Month @ ₹499"`.
- **Weaknesses / Improvements**: Phase 2 fixed gym register (`"fitness check-in"` instead of `"check-up recall"`). Properly blocked by Stage A in `/v1/tick` due to promo-only consent scope.

### `T30` — `dentists` / `m_001` (`Dr. Meera's Dental Clinic`) / `regulation_change`
- **Customer**: None | **Send As**: `vera` | **CTA**: `binary_yes_no` | **Suppression Key**: `compliance:dci_radiograph:2026` | **Eligibility**: Eligible
- **Body**: *"Dr. Meera, important compliance update (Dental Council of India circular 2026-11-04): DCI revised radiograph dose limits effective 2026-12-15. Maximum dose per IOPA exposure drops from 1.5 mSv to 1.0 mSv. E-speed film passes at the new limit; D-speed does not. Digital RVG sensors unaffected. Audit your X-ray setup before Dec 15; document E-speed or RVG in your SOPs. Want me to prepare a short SOP checklist for your setup?"*
- **Rationale**: Time-sensitive `regulation_change` grounded in Dental Council of India circular `2026-11-04` with deadline `2026-12-15`.
- **Facts Used**: `owner_first_name="Meera"`, `digest.d_2026W17_dci_radiograph` (`source`, `title`, `summary`, `actionable`), `deadline_iso="2026-12-15"`.
- **Weaknesses / Improvements**: Clinical, authoritative, exact dose metrics (`1.5 mSv` to `1.0 mSv`), clear deadline, practical binary CTA.
