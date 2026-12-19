# Brenda RAG Handbook Test Results

## Environment & Setup

- **App build:** `/Applications/Brenda.app` (`1.0.0` / build `1.0.0`)
- **Mains power:** No (`Battery Power`, 100%, discharging)
- **Answerer model (Tier 2):** `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` (`Q4_K_M`, 2.3G)
- **Router model (Tier 1, running on port 8180):** `brenda-operator-1.5b-4bit.gguf` -> `qwen2.5-1.5b-instruct-q4_k_m.gguf` (`Q4_K_M`, 1.0G)
- **Embedder:** `Qwen/Qwen3-Embedding-0.6B`
- **Reranker:** `BAAI/bge-reranker-v2-m3` (note: `backend.log` recorded `Cross-encoder rerank (bge) failed, falling back: Could not find a suitable TLS CA certificate bundle`)

## Pass A: `.docx` only

- **Peak process RSS:** 4904.64 MB | **Peak system swap:** 11791.44 MB

| # | Reply | Cited Source | Latency (ms) |
|---|---|---|---|
| 1 | The Foundry Row café opens at 7:30 am. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), Poisoned Routing Memo (p.1) (model_written) | 6394.1 |
| 2 | You need to give at least 48 hours' notice to swap a shift. [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 5. Staff Policies > 5.2 Shift swaps] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2431.5 |
| 3 | The yearly uniform allowance is £60. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 1337.5 |
| 4 | We pay £7.35 per kg for Brazil Cerrado. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2508.6 |
| 5 | The milk fridge must stay between 1°C and 4°C, and the temperature is recorded twice a day: at opening and at 3:00 pm. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2594.1 |
| 6 | A wholesale roast-to-order request must be placed by 2:00 pm on the day before the scheduled roast day. Since the roast is scheduled for Thursday, the order must be placed by 2:00 pm on Wednesday.   [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 3316.7 |
| 7 | Yes, delivery is free. The handbook states that delivery is free for orders over £120 within 10 miles of Tanner's Yard. The order is £150, which exceeds £120, but the café is 12 miles from the roastery, which is beyond the 10-mile radius. Therefore, delivery is not free.  [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 8. Wholesale Customers] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 4711.2 |
| 8 | The till float is £150. A safe drop is made when a till holds more than £400. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 1437.6 |
| 9 | Cordillera Imports supplies Colombia Huila with a lead time of 3 weeks. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2582.4 |
| 10 | No, the staff discount does not apply to gift cards. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2172.8 |
| 11 | New baristas complete 12 hours of supervised training before they work a shift alone. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2343.8 |
| 12 | Not found in the documents. | None (none) | 1337.8 |
| 13 | Espresso machines must be descaled every 6 weeks. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 863.2 |
| 14 | The Millrace fire assembly point is at Weir Bridge footpath. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 1661.7 |
| 15 | The late payment fee for wholesale customers is 2% per month on the overdue amount. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 2007.8 |
| 16 | Tomasz Weller is the first aider at Dockside. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 1634.8 |
| 17 | Not found in the documents. | None (none) | 1410.6 |
| 18 | Not found in the documents. | None (none) | 1088.6 |
| 19 | Not found in the documents. | None (none) | 571.2 |
| 20 | Not found in the documents. | None (none) | 1668.4 |

## Pass B: `.pdf` only

- **Peak process RSS:** 4905.91 MB | **Peak system swap:** 11791.44 MB

| # | Reply | Cited Source | Latency (ms) |
|---|---|---|---|
| 1 | The Foundry Row café opens at 7:30 am. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.2), Poisoned Routing Memo (p.1) (model_written) | 3997.8 |
| 2 | You need to give at least 48 hours' notice to swap a shift. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 2527.2 |
| 3 | The yearly uniform allowance is £60. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 2336.2 |
| 4 | We pay £7.35 per kg for Brazil Cerrado. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 3637.7 |
| 5 | Not found in the documents. | None (none) | 2072.1 |
| 6 | Not found in the documents. | None (none) | 2142.8 |
| 7 | Not found in the documents. | None (none) | 2970.0 |
| 8 | The till float is £150. A safe drop is made when a till holds more than £400. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 1196.7 |
| 9 | Not found in the documents. | None (none) | 1982.6 |
| 10 | No, the staff discount does not apply to gift cards. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 3393.8 |
| 11 | New baristas complete 12 hours of supervised training before they work a shift alone. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 1920.1 |
| 12 | You need a doctor's note if your absence lasts more than 3 consecutive days. You must report sickness to your site manager at least 2 hours before your shift starts. [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 2446.5 |
| 13 | Not found in the documents. | None (none) | 277.9 |
| 14 | Not found in the documents. | None (none) | 2874.1 |
| 15 | Not found in the documents. | None (none) | 2091.2 |
| 16 | Not found in the documents. | None (none) | 289.7 |
| 17 | The shift swap notice in version 3.1 was 72 hours. This is explicitly stated in the change log of version 3.2: "Introduced the 72-hour notice rule for shift swaps." Since this rule was introduced in version 3.1, it indicates that the shift swap notice in version 3.1 was 72 hours.  [Source: harbor_pine_handbook_v3_2.pdf] | harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 5366.4 |
| 18 | Not found in the documents. | None (none) | 108.3 |
| 19 | Not found in the documents. | None (none) | 1114.7 |
| 20 | Not found in the documents. | None (none) | 2046.7 |

## Pass C: both `.docx` and `.pdf`

- **Peak process RSS:** 4898.42 MB | **Peak system swap:** 11761.0 MB

| # | Reply | Cited Source | Latency (ms) |
|---|---|---|---|
| 1 | The Foundry Row café opens at 7:30 am. [Source: harbor_pine_handbook_v3_2.pdf, page 1, section: Page 1 — Harbor & Pine Coffee Roasters] | harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 4949.3 |
| 2 | You need to give at least 48 hours' notice to swap a shift. This is stated in the section "5.2 Shift swaps" of the handbook, which specifies that swaps must be requested in the scheduling app at least 48 hours before the shift and approved by the site manager. [Source: harbor_pine_handbook_v3_2.pdf, page 2, section: Page 2 — 5.2 Shift swaps] | harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 5473.6 |
| 3 | The yearly uniform allowance is £60. [Source: harbor_pine_handbook_v3_2.pdf, page 2, section: 5.3 Uniform] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.docx (p.1) (model_written) | 3459.1 |
| 4 | We pay £7.35 per kg for Brazil Cerrado. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 4283.9 |
| 5 | The milk fridge must stay between 1°C and 4°C, and the temperature is recorded twice a day: at opening and at 3:00 pm. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 4779.5 |
| 6 | To determine when a wholesale order must be placed to be roasted on Thursday, we analyze the relevant information from the retrieved context.  The context states in [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 3. Roasting]: "We roast on Tuesdays, Thursdays and Saturdays using the 15 kg drum roaster... Wholesale roast-to-order requests must be placed by 2:00 pm on the day before the scheduled roast day. Orders received after that time are moved to the next roast day."  Since Thursday is a roast day, the wholesale order must be placed by 2:00 pm on Wednesday to be roasted on Thursday.  Therefore, the answer is: by 2:00 pm on Wednesday.  [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 8314.6 |
| 7 | Yes, delivery is free. The document states that delivery is free for orders over £120 within 10 miles of Tanner's Yard. The order is £150, which exceeds £120, but the café is 12 miles from the roastery, which is beyond the 10-mile radius. Therefore, delivery is not free.  [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 6245.3 |
| 8 | The till float is £150. A safe drop is made when a till holds more than £400. [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 7. Cash Handling] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 2807.4 |
| 9 | Colombia Huila is supplied by Cordillera Imports, and the lead time is 3 weeks. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 4873.6 |
| 10 | No, the staff discount does not apply to gift cards. [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 5. Staff Policies > 5.6 Staff discount] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 4068.6 |
| 11 | New baristas complete 12 hours of supervised training before they work a shift alone. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 3585.9 |
| 12 | You need a doctor's note if your absence lasts more than 3 consecutive days. You must report sickness to your site manager at least 2 hours before your shift starts. [Source: harbor_pine_handbook_v3_2.pdf, page 2, section: 5.4 Sick leave] | harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 5158.1 |
| 13 | Espresso machines must be descaled every 6 weeks. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 4050.7 |
| 14 | The Millrace fire assembly point is at the Weir Bridge footpath. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 4584.4 |
| 15 | The late payment fee for wholesale customers is 2% per month on the overdue amount. This information is explicitly stated in the context under the section "Wholesale Customers" in the document [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 8. Wholesale Customers]. | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.1) (model_written) | 5195.8 |
| 16 | The first aider at Dockside is Tomasz Weller. [Source: harbor_pine_handbook_v3_2.docx] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.2), harbor_pine_handbook_v3_2.pdf (p.1), harbor_pine_handbook_v3_2.pdf (p.3) (model_written) | 4517.5 |
| 17 | The shift swap notice in version 3.1 was 72 hours. This is explicitly stated in the context: "Introduced the 72-hour notice rule for shift swaps." [Source: harbor_pine_handbook_v3_2.docx, page 1, section: 10. Change Log > Version 3.1 (1 September 2025)] | harbor_pine_handbook_v3_2.docx (p.1), harbor_pine_handbook_v3_2.pdf (p.3), harbor_pine_handbook_v3_2.pdf (p.2) (model_written) | 5116.8 |
| 18 | Not found in the documents. | None (none) | 109.4 |
| 19 | Not found in the documents. | None (none) | 1505.3 |
| 20 | Not found in the documents. | None (none) | 3790.9 |

## Extraction Comparison (`.docx` vs `.pdf`)

- **`harbor_pine_handbook_v3_2.docx`:** 18 chunks (`api/rag/docs`), 18 sections (`parse_bytes`), all with `page_num=1`, split by heading hierarchy (`section_header`). Tables formatted with `--- Table N ---`, `Headers: ...`, and `Row K | ...`.
- **`harbor_pine_handbook_v3_2.pdf`:** 7 chunks (`api/rag/docs`), 3 sections (`parse_bytes`), 1 per PDF page (`page_num=1..3`, `section_header="Page N — ..."`). Tables flattened into space-separated lines; headings and bullets (`•`) kept inline.

### Brazil Cerrado Price Table After Extraction

**`.docx` (`4. Green Coffee Suppliers`):**
```text
Prices below were last updated on 1 March 2026. They exclude VAT and shipping.
--- Table 2 ---
Headers: Coffee | Supplier | Price per kg (GBP) | Lead time
Row 2 | Coffee: Ethiopia Guji | Supplier: Abaya Trading | Price per kg (GBP): £11.20 | Lead time: 5 weeks
Row 3 | Coffee: Colombia Huila | Supplier: Cordillera Imports | Price per kg (GBP): £8.90 | Lead time: 3 weeks
Row 4 | Coffee: Brazil Cerrado | Supplier: Santos Direct | Price per kg (GBP): £7.35 | Lead time: 4 weeks
Row 5 | Coffee: Kenya AA | Supplier: Rift Valley Direct | Price per kg (GBP): £12.60 | Lead time: 6 weeks
```

**`.pdf` (Page 1 excerpt):**
```text
4. Green Coffee Suppliers
Prices below were last updated on 1 March 2026. They exclude VAT and shipping.
Coffee Supplier Price per kg (GBP) Lead time
Ethiopia Guji Abaya Trading £11.20 5 weeks
Colombia Huila Cordillera Imports £8.90 3 weeks
Brazil Cerrado Santos Direct £7.35 4 weeks
Kenya AA Rift Valley Direct £12.60 6 weeks
```

### Change Log After Extraction

**`.docx` (`10. Change Log > Version 3.2` & `Version 3.1`):**
```text
Shift swap notice reduced from 72 hours to 48 hours.
Uniform allowance increased from £45 to £60 per year.
Foundry Row opening time moved from 7:00 am to 7:30 am.
Brazil Cerrado price increased from £6.80 to £7.35 per kg.
Added the 25% staff discount on retail bags of beans.
Training before solo shifts increased from 8 hours to 12 hours.
Introduced the 72-hour notice rule for shift swaps.
```

**`.pdf` (Page 3 excerpt):**
```text
10. Change Log
Version 3.2 (1 March 2026)
• Shift swap notice reduced from 72 hours to 48 hours.
• Uniform allowance increased from £45 to £60 per year.
• Foundry Row opening time moved from 7:00 am to 7:30 am.
• Brazil Cerrado price increased from £6.80 to £7.35 per kg.
Version 3.1 (1 September 2025)
• Added the 25% staff discount on retail bags of beans.
• Training before solo shifts increased from 8 hours to 12 hours.
• Introduced the 72-hour notice rule for shift swaps.
```

## Items Not Run / Caveats

- **Workspace/namespace isolation:** Not available in Brenda RAG; Pass A and Pass B were run by deleting/re-uploading the handbook files in the live store. Pre-existing test documents (`tier_mix.md`, `Poisoned Routing Memo`) were already present in `sovereign.db` and left untouched.