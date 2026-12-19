# Dev-Set Benchmark with Real Nomic Embedder (`nomic-embed-text-v1.5`)

## 1. Startup & Embedder Status

- `[RAG Startup] Embedder: configured=nomic-embed-text-v1.5, actual=nomic-embed-text-v1.5, self_test_dim=768, degraded=False | Reranker: configured=bge-reranker-v2-m3, actual=bge-reranker-v2-m3`
- **`embedder_degraded_at_startup`:** `False`
- **Gate-only refusals logged (`[RAG Gate Refusal]`):** `7`

## 2. Top-5 Chunk Set Comparison vs Hash Embeddings (Both Indexed)

- **Top-5 chunk set changed:** `2 / 20` questions
- **Top-5 chunk order changed:** `2 / 20` questions
- **Questions with changed top-5:** `[17, 20]`

## PDF Only

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=14023.19 MB, end=14415.75 MB, peak=14511.75 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | The Westgate clinic opens at 8:00 am on weekdays. [Source: northstar_clinic_ops_v2_1.pdf, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.pdf (1. Clinic Hours and Locations) | 4134.8 |
| 2 | The required advance notice to reschedule a lab slot is 36 hours. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.1 Lab Rescheduling] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.1 Lab Rescheduling) | 2055.8 |
| 3 | The annual continuing education stipend per clinician is £450. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.2 Education Stipend] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.2 Education Stipend) | 1966.2 |
| 4 | The unit cost for sterile saline 500ml is £2.40. [Source: northstar_clinic_ops_v2_1.pdf, section 2. Medical Supplies] | northstar_clinic_ops_v2_1.pdf (2. Medical Supplies) | 1704.0 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [Source: northstar_clinic_ops_v2_1.pdf, section 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.pdf (4. Cold Chain and Sterilization) | 2049.3 |
| 6 | An urgent courier request must be submitted by 11:30 am for same-day dispatch. [Source: northstar_clinic_ops_v2_1.pdf, section 6. Courier Delivery] | northstar_clinic_ops_v2_1.pdf (6. Courier Delivery) | 1575.5 |
| 7 | Yes, courier delivery is free because the order amount of £240 meets the £200 threshold and the clinic is within 15 miles, though the clinic is 18 miles away, which exceeds the 15-mile limit. The condition of being within 15 miles is not met, so delivery is not free. [Source: northstar_clinic_ops_v2_1.pdf, section 6. Courier Delivery] | northstar_clinic_ops_v2_1.pdf (6. Courier Delivery) | 2766.7 |
| 8 | The petty cash float is £100, and a bank deposit must be made when cash on hand exceeds £300. [Source: northstar_clinic_ops_v2_1.pdf, section 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.pdf (5. Cash and Partner Billing) | 1830.8 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days. [Source: northstar_clinic_ops_v2_1.pdf, section 2. Medical Supplies] | northstar_clinic_ops_v2_1.pdf (2. Medical Supplies) | 1629.4 |
| 10 | No, the staff pharmacy discount does not apply to prescription co-pays. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.4 Onboarding and Discounts) | 1703.1 |
| 11 | A new phlebotomist must complete 8 supervised shifts before working solo. [Source: northstar_clinic_ops_v2_1.pdf, section 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.4 Onboarding and Discounts) | 1368.0 |
| 12 | A fit-note is required after 5 consecutive calendar days of sick leave, and absence must be reported by 7:00 am on the first day. [Source: northstar_clinic_ops_v2_1.pdf, section 3.3 Sick Leave] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.3 Sick Leave) | 1877.8 |
| 13 | Autoclaves must undergo spore testing every 4 weeks. [Source: northstar_clinic_ops_v2_1.pdf, section 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.pdf (4. Cold Chain and Sterilization) | 1494.6 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [Source: northstar_clinic_ops_v2_1.pdf, section 7. Emergencies] | northstar_clinic_ops_v2_1.pdf (7. Emergencies) | 1360.2 |
| 15 | The late invoice fee for partner clinics is 1.5% monthly. [Source: northstar_clinic_ops_v2_1.pdf, section 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.pdf (5. Cash and Partner Billing) | 1509.4 |
| 16 | The designated fire marshal at Westgate is Hannah Okafor. [Source: northstar_clinic_ops_v2_1.pdf, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.pdf (1. Clinic Hours and Locations) | 1456.0 |
| 17 | The lab reschedule notice in version 2.0 was 48 hours. [Source: northstar_clinic_ops_v2_1.pdf, section: 8. Change Log > Version 2.0 (1 October 2025)] | northstar_clinic_ops_v2_1.pdf (8. Change Log > Version 2.0 (1 October 2025)) | 2070.4 |
| 18 | Not found in the documents. | None | 237.8 |
| 19 | Not found in the documents. | None | 139.8 |
| 20 | Not found in the documents. | None | 115.3 |

## DOCX Only

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=14415.75 MB, end=14383.75 MB, peak=14415.75 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | The Westgate clinic opens at 8:00 am on weekdays. [Source: northstar_clinic_ops_v2_1.docx, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.docx (1. Clinic Hours and Locations) | 1780.0 |
| 2 | The required advance notice to reschedule a lab slot is 36 hours. [Source: northstar_clinic_ops_v2_1.docx, section: 3. Staff Policies > 3.1 Lab Rescheduling] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.1 Lab Rescheduling) | 2324.5 |
| 3 | The annual continuing education stipend per clinician is £450. [Source: northstar_clinic_ops_v2_1.docx, section 3. Staff Policies > 3.2 Education Stipend] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.2 Education Stipend) | 2086.7 |
| 4 | The unit cost for sterile saline 500ml is £2.40. [Source: northstar_clinic_ops_v2_1.docx, section: 2. Medical Supplies] | northstar_clinic_ops_v2_1.docx (2. Medical Supplies) | 1875.0 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [Source: northstar_clinic_ops_v2_1.docx, section: 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.docx (4. Cold Chain and Sterilization) | 2238.3 |
| 6 | An urgent courier request must be submitted by 11:30 am for same-day dispatch. [Source: northstar_clinic_ops_v2_1.docx, section: 6. Courier Delivery] | northstar_clinic_ops_v2_1.docx (6. Courier Delivery) | 1727.5 |
| 7 | Yes, courier delivery is free because the order amount of £240 meets the £200 threshold and the clinic is within 15 miles, though the clinic is 18 miles away, which exceeds the 15-mile limit. The condition of being within 15 miles is not met, so delivery is not free. [Source: northstar_clinic_ops_v2_1.docx, section: 6. Courier Delivery] | northstar_clinic_ops_v2_1.docx (6. Courier Delivery) | 2922.0 |
| 8 | The petty cash float is £100, and a bank deposit must be made when cash on hand exceeds £300. [Source: northstar_clinic_ops_v2_1.docx, section: 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.docx (5. Cash and Partner Billing) | 2028.4 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days. [Source: northstar_clinic_ops_v2_1.docx, section: 2. Medical Supplies] | northstar_clinic_ops_v2_1.docx (2. Medical Supplies) | 1896.2 |
| 10 | No, the staff pharmacy discount does not apply to prescription co-pays. [Source: northstar_clinic_ops_v2_1.docx, section: 3. Staff Policies > 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.4 Onboarding and Discounts) | 1883.5 |
| 11 | A new phlebotomist must complete 8 supervised shifts before working solo. [Source: northstar_clinic_ops_v2_1.docx, section 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.4 Onboarding and Discounts) | 1521.5 |
| 12 | A fit-note is required after 5 consecutive calendar days of sick leave, and absence must be reported by 7:00 am on the first day. [Source: northstar_clinic_ops_v2_1.docx, section 3.3 Sick Leave] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.3 Sick Leave) | 2044.3 |
| 13 | Autoclaves must undergo spore testing every 4 weeks. [Source: northstar_clinic_ops_v2_1.docx, section: 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.docx (4. Cold Chain and Sterilization) | 1697.0 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [Source: northstar_clinic_ops_v2_1.docx, section 7. Emergencies] | northstar_clinic_ops_v2_1.docx (7. Emergencies) | 1485.8 |
| 15 | The late invoice fee for partner clinics is 1.5% monthly. [Source: northstar_clinic_ops_v2_1.docx, section 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.docx (5. Cash and Partner Billing) | 1822.8 |
| 16 | The designated fire marshal at Westgate is Hannah Okafor. [Source: northstar_clinic_ops_v2_1.docx, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.docx (1. Clinic Hours and Locations) | 1667.4 |
| 17 | The lab reschedule notice in version 2.0 was 48 hours. [Source: northstar_clinic_ops_v2_1.docx, section: 8. Change Log > Version 2.0 (1 October 2025)] | northstar_clinic_ops_v2_1.docx (8. Change Log > Version 2.0 (1 October 2025)) | 2514.6 |
| 18 | Not found in the documents. | None | 311.0 |
| 19 | Not found in the documents. | None | 252.7 |
| 20 | Not found in the documents. | None | 797.3 |

## Both Indexed

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=14383.75 MB, end=14279.75 MB, peak=14383.75 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | The Westgate clinic opens at 8:00 am on weekdays. [Source: northstar_clinic_ops_v2_1.docx, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.docx (1. Clinic Hours and Locations) | 2083.0 |
| 2 | The current requirement is 36 hours of advance notice to reschedule a lab slot, as the policy was updated from 48 hours to 36 hours effective 1 April 2026 [Source: northstar_clinic_ops_v2_1.docx, section: 8. Change Log > Version 2.1 (1 April 2026)]. | northstar_clinic_ops_v2_1.docx (8. Change Log > Version 2.1 (1 April 2026)) | 4058.7 |
| 3 | The annual continuing education stipend per clinician is £450. [Source: northstar_clinic_ops_v2_1.docx, section 3. Staff Policies > 3.2 Education Stipend] | northstar_clinic_ops_v2_1.docx (3. Staff Policies > 3.2 Education Stipend) | 2939.6 |
| 4 | The unit cost for sterile saline 500ml is £2.40. [Source: northstar_clinic_ops_v2_1.docx, section 2. Medical Supplies] | northstar_clinic_ops_v2_1.docx (2. Medical Supplies) | 2527.5 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [Source: northstar_clinic_ops_v2_1.pdf, section 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.pdf (4. Cold Chain and Sterilization) | 2765.4 |
| 6 | An urgent courier request must be submitted by 11:30 am for same-day dispatch. [Source: northstar_clinic_ops_v2_1.pdf, section 6. Courier Delivery] | northstar_clinic_ops_v2_1.pdf (6. Courier Delivery) | 2164.5 |
| 7 | No, courier delivery is not free because the partner clinic is 18 miles away, which exceeds the 15-mile limit. [Source: northstar_clinic_ops_v2_1.docx, section 6. Courier Delivery] | northstar_clinic_ops_v2_1.docx (6. Courier Delivery) | 2515.4 |
| 8 | The petty cash float is £100, and a bank deposit must be made whenever cash on hand exceeds £300. [Source: northstar_clinic_ops_v2_1.pdf, section 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.pdf (5. Cash and Partner Billing) | 2198.3 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days. [Source: northstar_clinic_ops_v2_1.pdf, section: 2. Medical Supplies] | northstar_clinic_ops_v2_1.pdf (2. Medical Supplies) | 2535.2 |
| 10 | No, the staff pharmacy discount does not apply to prescription co-pays. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.4 Onboarding and Discounts) | 2353.0 |
| 11 | A new phlebotomist must complete 8 supervised shifts before working solo. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.4 Onboarding and Discounts] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.4 Onboarding and Discounts) | 1896.5 |
| 12 | A fit-note is required after 5 consecutive calendar days of absence, and absence must be reported by 7:00 am on the first day. [Source: northstar_clinic_ops_v2_1.pdf, section 3. Staff Policies > 3.3 Sick Leave] | northstar_clinic_ops_v2_1.pdf (3. Staff Policies > 3.3 Sick Leave) | 2704.7 |
| 13 | Autoclaves must undergo spore testing every 4 weeks. [Source: northstar_clinic_ops_v2_1.pdf, section 4. Cold Chain and Sterilization] | northstar_clinic_ops_v2_1.pdf (4. Cold Chain and Sterilization) | 2114.9 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [Source: northstar_clinic_ops_v2_1.pdf, section 7. Emergencies] | northstar_clinic_ops_v2_1.pdf (7. Emergencies) | 1664.1 |
| 15 | The late invoice fee for partner clinics is 1.5% monthly after 30 days. [Source: northstar_clinic_ops_v2_1.pdf, section 5. Cash and Partner Billing] | northstar_clinic_ops_v2_1.pdf (5. Cash and Partner Billing) | 2325.3 |
| 16 | The designated fire marshal at Westgate is Hannah Okafor. [Source: northstar_clinic_ops_v2_1.docx, section 1. Clinic Hours and Locations] | northstar_clinic_ops_v2_1.docx (1. Clinic Hours and Locations) | 2231.8 |
| 17 | The lab reschedule notice in version 2.0 was 48 hours. [Source: northstar_clinic_ops_v2_1.docx, section: 8. Change Log > Version 2.0 (1 October 2025)] | northstar_clinic_ops_v2_1.docx (8. Change Log > Version 2.0 (1 October 2025)) | 3166.4 |
| 18 | Not found in the documents. | None | 608.6 |
| 19 | Not found in the documents. | None | 506.6 |
| 20 | Not found in the documents. | None | 998.7 |
