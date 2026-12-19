# NEW Retrieval Report (Post-Fix)

## Environment & Power

- **Power source:** `Now drawing from 'Battery Power'
 -InternalBattery-0 (id=7143523)	91%; discharging; 9:30 remaining present: true`
- **Paraphrase benchmark swap:** `5813.44 -> 7015.81 MB` (peak `7023.81 MB`), peak RSS `5203.28 MB`
- **20 PDF/DOCX + 40 Qs swap:** `7057.69 -> 6959.75 MB` (peak `7119.75 MB`), peak RSS `6996.0 MB`

## 1. Paraphrase Evaluation Set (NEW Retrieval)

| Split | FTS R@5 | Dense R@5 | Fused R@5 | Rerank R@5 | False Refusal (Ans) | Gate Ref (Ans) | Model Ref (Ans) | Wrong Ans (Unans) | Gate Ref (Unans) | Model Ref (Unans) | Correctness (Ans) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | 0.9667 | 1.0 | 1.0 | 1.0 | 0.1 | 0/30 | 3/30 | 0.0 | 0/10 | 10/10 | 0.8333 |
| held_out | 1.0 | 1.0 | 1.0 | 1.0 | 0.1333 | 0/30 | 4/30 | 0.0 | 0/10 | 10/10 | 0.7667 |

### Per-Layout Breakdown (NEW)

| Split | Layout Doc | R@5 | False Refusal | Correctness |
|---|---|---|---|---|
| dev | 01_narrative.md | 1.0 | 0.0 | 1.0 |
| dev | 02_bullets.md | 1.0 | 0.4 | 0.6 |
| dev | 03_wide_tables.md | 1.0 | 0.2 | 0.8 |
| dev | 04_numbered_clauses.md | 1.0 | 0.0 | 1.0 |
| dev | 05_faq.md | 1.0 | 0.0 | 0.6 |
| dev | 06_changelog.md | 1.0 | 0.0 | 1.0 |
| held_out | 01_narrative.md | 1.0 | 0.4 | 0.6 |
| held_out | 02_bullets.md | 1.0 | 0.2 | 0.8 |
| held_out | 03_wide_tables.md | 1.0 | 0.0 | 1.0 |
| held_out | 04_numbered_clauses.md | 1.0 | 0.0 | 0.8 |
| held_out | 05_faq.md | 1.0 | 0.0 | 0.6 |
| held_out | 06_changelog.md | 1.0 | 0.2 | 0.8 |

### Failures (NEW)

**dev (5 failures):**

- **Q7 (02_bullets.md):** When does an unused door pass stop working? -> `Not found in the documents.` | Chunks: `05_faq.md (0.0023); 02_bullets.md (0.0005); 01_narrative.md (0.0002)`
- **Q10 (02_bullets.md):** By what evening hour must outside guests depart? -> `Not found in the documents.` | Chunks: `02_bullets.md (0.0464); 01_narrative.md (0.0024)`
- **Q12 (03_wide_tables.md):** How long are snapshots kept in the Frankfurt cold archive? -> `Not found in the documents.` | Chunks: `03_wide_tables.md (0.0032); 02_bullets.md (0.0002)`
- **Q21 (05_faq.md):** What is the reimbursement ceiling for a home desk or chair? -> `The reimbursement ceiling for a home desk or chair is £350. [Source: 05_faq.md, section: Employee Benefits — Frequently Asked Questions]` | Chunks: `05_faq.md (0.0998)`
- **Q25 (05_faq.md):** Over how many paychecks is a transit pass loan repaid? -> `The transit pass loan is repaid over 12 paychecks. [Source: 05_faq.md, section: Employee Benefits — Frequently Asked Questions]` | Chunks: `05_faq.md (0.3923)`

**held_out (7 failures):**

- **Q1 (01_narrative.md):** What distance behind a stalled vehicle must warning cones be set? -> `Not found in the documents.` | Chunks: `01_narrative.md (0.0214)`
- **Q3 (01_narrative.md):** Do clear skies exempt drivers from carrying snow chains in winter? -> `Not found in the documents.` | Chunks: `01_narrative.md (0.0842)`
- **Q9 (02_bullets.md):** When are safety glasses optional inside laser bays? -> `Not found in the documents.` | Chunks: `02_bullets.md (0.7458)`
- **Q16 (04_numbered_clauses.md):** How many supplier proposals are needed for a £15,000 tool? -> `Three supplier proposals are needed for a £15,000 tool. [Source: 04_numbered_clauses.md, section: Vendor Procurement Charter]` | Chunks: `04_numbered_clauses.md (0.1012)`
- **Q24 (05_faq.md):** Is interest charged on the annual train ticket loan? -> `No interest is charged on the annual train ticket loan. [Source: 05_faq.md, section: Employee Benefits — Frequently Asked Questions]` | Chunks: `05_faq.md (0.369)`
- **Q25 (05_faq.md):** Who provides the voucher for an annual eye exam? -> `The company provides the voucher for an annual eye exam. [Source: 05_faq.md, section: Employee Benefits — Frequently Asked Questions]` | Chunks: `05_faq.md (0.6457)`
- **Q30 (06_changelog.md):** When did version 4.2 ship? -> `Not found in the documents.` | Chunks: `06_changelog.md (0.0027)`

## 2. Ten Two-Condition Tests (5 Runs Each, Real `Qwen3-4B`)

| Case | Pass Count |
|---|---|
| delivery_both_met | 5/5 |
| delivery_distance_fails | 5/5 |
| delivery_amount_fails | 5/5 |
| discount_item_excluded | 5/5 |
| discount_stacking_excluded | 5/5 |
| discount_eligible_met | 5/5 |
| eligibility_tenure_fails | 5/5 |
| eligibility_part_time_fails | 5/5 |
| eligibility_both_met | 5/5 |
| eligibility_training_solo | 5/5 |

## 3. Q7 Across All Three Index Configurations

### handbook

- **pdf_only:** Yes, delivery is free because the order is £150, which exceeds £120, and the café is within 10 miles of Tanner's Yard. [Source: harbor_pine_handbook_v3_2.pdf, section 8. Wholesale Customers]
- **docx_only:** Yes, delivery is free because the order is £150, which exceeds the £120 threshold, and the café is within 10 miles of Tanner's Yard. [Source: harbor_pine_handbook_v3_2.docx, section: 8. Wholesale Customers]
- **both_indexed:** Delivery is not free because the customer is beyond the 10-mile radius. [Source: harbor_pine_handbook_v3_2.docx, section 8. Wholesale Customers]

### northstar

- **pdf_only:** Courier delivery is not free because the partner clinic is beyond the 15-mile distance limit. [Source: northstar_clinic_ops_v2_1.pdf, section 6. Courier Delivery]
- **docx_only:** Courier delivery is not free because the partner clinic is outside the 15-mile radius. [Source: northstar_clinic_ops_v2_1.docx, section: 6. Courier Delivery]
- **both_indexed:** Courier delivery is not free because the partner clinic is outside the 15-mile radius. [Source: northstar_clinic_ops_v2_1.docx, section 6. Courier Delivery]

## 4. 20 Real PDF/DOCX Docs + 40 Hashed Paraphrased Questions

- **Questions SHA-256:** `81a43f2ab68c09b041c40e4cc77533aa72c00b132d505dc361c604a7201e1bc0`
- **Extraction issues:** `0` | **Retrieval misses:** `0`
- **Recall@5:** `1.0` | **Correctness:** `0.925`

- **Failure Q9 (03_solar_farm, answerer_or_refusal):** How fast must Helios disconnect during a grid fault? | Expected `150 ms` | Got `Helios must disconnect within 150 milliseconds during a grid fault. [Source: 03_solar_farm.docx, section: Helios Peak Array — Operations Standard > 3. Numbered Clauses]`
- **Failure Q10 (03_solar_farm, answerer_or_refusal):** At what temperature limit must Helios inverters stay? | Expected `65 C` | Got `The temperature limit for Helios inverters is 65°C. [Source: 03_solar_farm.docx, section: Helios Peak Array — Operations Standard > 2. Operational Bullet Rules]`
- **Failure Q21 (06_bakery_chain, answerer_or_refusal):** How long is CrustCraft's allergen cleaning cycle? | Expected `40-minute` | Got `The allergen cleaning cycle at CrustCraft is 40 minutes. [Source: 06_bakery_chain.docx, section: CrustCraft Wholesale — Operations Standard > 3. Numbered Clauses]`