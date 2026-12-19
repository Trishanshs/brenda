# Dev-Set RAG Fixes Verification Report

## 1. Startup Models & TLS Findings

- **Embedder:** Configured `nomic-embed-text-v1.5` (`http://127.0.0.1:8183/v1/embeddings`), actual `local_hash_embedding` (port `8183` not listening because `~/.brenda/models/nomic-embed-text-v1.5-Q4_K_M.gguf` is absent; repo has `models/nomic-embed.gguf`).
- **Reranker:** Configured `bge-reranker-v2-m3`, actual `bge-reranker-v2-m3` (loaded offline with `HF_HUB_OFFLINE=1` & `local_files_only=True`).
- **TLS root cause:** Running uvicorn inherited `REQUESTS_CA_BUNDLE` / `SSL_CERT_FILE` pointing to a stale `/var/folders/.../proxy_cert_*.pem` and `HTTPS_PROXY=http://127.0.0.1:65467`; offline loading avoids any network/TLS call.

## 2. PDF Chunking Before vs After

- **Before (page-based):** 3 sections (1 per page)
- **After (heading-based):** 12 sections / 12 chunks (matching `.docx`: 13 chunks)

## 3. Determinism (20 Dev Questions × 5 Runs, `temperature=0.0, seed=42`)

- **Questions with changed answers:** 0 / 20

## 4. Dev-Set Passes (Power: Battery Power — mains power not connected)

### PDF Only

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=11168.94 MB, end=13443.69 MB, peak=13555.69 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | 8:00 am [1] [Source: northstar_clinic_ops_v2_1.pdf, p.1] | northstar_clinic_ops_v2_1.pdf (p.1, 1. Clinic Hours and Locations) | 5108.0 |
| 2 | 36 hours [1] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.1 Lab Rescheduling) | 1154.5 |
| 3 | £450 [1] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.2 Education Stipend) | 875.6 |
| 4 | £2.40 [1] [Source: northstar_clinic_ops_v2_1.pdf, p.1] | northstar_clinic_ops_v2_1.pdf (p.1, 2. Medical Supplies) | 845.9 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [1] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 4. Cold Chain and Sterilization) | 1485.7 |
| 6 | By 11:30 am [1]. [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 6. Courier Delivery) | 796.4 |
| 7 | Yes [1] (Source: northstar_clinic_ops_v2_1.pdf) | northstar_clinic_ops_v2_1.pdf (p.3, 6. Courier Delivery) | 751.0 |
| 8 | The petty cash float is £100, and a bank deposit must be made whenever cash on hand exceeds £300. [1] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 5. Cash and Partner Billing) | 1290.7 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days [1]. [Source: northstar_clinic_ops_v2_1.pdf, p.1] | northstar_clinic_ops_v2_1.pdf (p.1, 2. Medical Supplies) | 1104.6 |
| 10 | No [1] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.4 Onboarding and Discounts) | 666.3 |
| 11 | 8 [1] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.4 Onboarding and Discounts) | 344.6 |
| 12 | A fit-note is required after 5 consecutive calendar days of absence, and absence must be reported by 7:00 am on the first day [1]. [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.3 Sick Leave) | 1348.1 |
| 13 | Every 4 weeks [1]. [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 4. Cold Chain and Sterilization) | 627.6 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [1] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 7. Emergencies) | 835.5 |
| 15 | 1.5% [1] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 5. Cash and Partner Billing) | 614.0 |
| 16 | Hannah Okafor [1] [Source: northstar_clinic_ops_v2_1.pdf, p.1] | northstar_clinic_ops_v2_1.pdf (p.1, 1. Clinic Hours and Locations) | 666.2 |
| 17 | 48-hour notice [1] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 8. Change Log > Version 2.0 (1 October 2025)) | 802.3 |
| 18 | Not found in the documents. | None | 309.4 |
| 19 | Not found in the documents. | None | 132.4 |
| 20 | Not found in the documents. | None | 107.8 |

### DOCX Only

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=13443.69 MB, end=13435.69 MB, peak=13443.69 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | 8:00 am [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 1. Clinic Hours and Locations) | 1037.4 |
| 2 | 36 hours [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.1 Lab Rescheduling) | 1145.7 |
| 3 | £450 [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.2 Education Stipend) | 882.4 |
| 4 | £2.40 [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 2. Medical Supplies) | 1000.9 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 4. Cold Chain and Sterilization) | 1552.6 |
| 6 | By 11:30 am [1]. [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 6. Courier Delivery) | 773.3 |
| 7 | Yes [1] (Source: northstar_clinic_ops_v2_1.docx) | northstar_clinic_ops_v2_1.docx (p.1, 6. Courier Delivery) | 907.0 |
| 8 | The petty cash float is £100, and a bank deposit must be made whenever cash on hand exceeds £300. [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 5. Cash and Partner Billing) | 1289.1 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days [1]. [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 2. Medical Supplies) | 1270.4 |
| 10 | No [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.4 Onboarding and Discounts) | 655.6 |
| 11 | 8 [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.4 Onboarding and Discounts) | 451.1 |
| 12 | A fit-note is required after 5 consecutive calendar days of absence, and absence must be reported by 7:00 am on the first day [1]. [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.3 Sick Leave) | 1404.3 |
| 13 | Every 4 weeks [1]. [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 4. Cold Chain and Sterilization) | 752.5 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 7. Emergencies) | 915.4 |
| 15 | 1.5% [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 5. Cash and Partner Billing) | 882.1 |
| 16 | Hannah Okafor [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 1. Clinic Hours and Locations) | 822.0 |
| 17 | 48 hours [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 8. Change Log > Version 2.0 (1 October 2025)) | 1102.4 |
| 18 | Not found in the documents. | None | 286.3 |
| 19 | Not found in the documents. | None | 225.3 |
| 20 | Not found in the documents. | None | 294.3 |

### Both Indexed

- **Answered (non-refusal):** 17 / 20
- **Swap:** start=13435.69 MB, end=13679.62 MB, peak=13679.62 MB

| # | Answer | Citations | Latency (ms) |
|---|---|---|---|
| 1 | 8:00 am [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 1. Clinic Hours and Locations) | 1541.4 |
| 2 | 36 hours [1, 2, 4, 5] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.1 Lab Rescheduling) | 2218.9 |
| 3 | £450 [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.2 Education Stipend) | 1459.4 |
| 4 | £2.40 [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 2. Medical Supplies) | 1609.6 |
| 5 | The vaccine fridge must stay between 2°C and 8°C and is logged twice daily at 8:30 am and 4:30 pm. [1] [2] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 4. Cold Chain and Sterilization), northstar_clinic_ops_v2_1.docx (p.1, 4. Cold Chain and Sterilization) | 1930.3 |
| 6 | By 11:30 am [1, 2]. [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 6. Courier Delivery) | 1144.2 |
| 7 | No [1, 2] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 6. Courier Delivery) | 1137.2 |
| 8 | The petty cash float is £100, and a bank deposit must be made whenever cash on hand exceeds £300. [1] [2] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 5. Cash and Partner Billing), northstar_clinic_ops_v2_1.docx (p.1, 5. Cash and Partner Billing) | 1653.8 |
| 9 | SafeCare Ltd supplies nitrile gloves with a lead time of 10 days [1]. [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 2. Medical Supplies) | 1839.1 |
| 10 | No [1, 2] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.4 Onboarding and Discounts) | 1034.1 |
| 11 | 8 [1, 2] [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.4 Onboarding and Discounts) | 697.9 |
| 12 | A fit-note is required after 5 consecutive calendar days of absence, and absence must be reported by 7:00 am on the first day [1][2]. [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 3. Staff Policies > 3.3 Sick Leave), northstar_clinic_ops_v2_1.docx (p.1, 3. Staff Policies > 3.3 Sick Leave) | 1890.4 |
| 13 | Every 4 weeks [1, 2]. [Source: northstar_clinic_ops_v2_1.pdf, p.2] | northstar_clinic_ops_v2_1.pdf (p.2, 4. Cold Chain and Sterilization) | 1228.5 |
| 14 | The Southbank fire assembly point is the Riverside Car Park north gate. [1] [2] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 7. Emergencies), northstar_clinic_ops_v2_1.docx (p.1, 7. Emergencies) | 1272.1 |
| 15 | 1.5% monthly late invoice fee [1][2] [Source: northstar_clinic_ops_v2_1.pdf, p.3] | northstar_clinic_ops_v2_1.pdf (p.3, 5. Cash and Partner Billing), northstar_clinic_ops_v2_1.docx (p.1, 5. Cash and Partner Billing) | 1343.9 |
| 16 | Hannah Okafor [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 1. Clinic Hours and Locations) | 1347.3 |
| 17 | 48 hours [1] [Source: northstar_clinic_ops_v2_1.docx, p.1] | northstar_clinic_ops_v2_1.docx (p.1, 8. Change Log > Version 2.0 (1 October 2025)) | 1731.4 |
| 18 | Not found in the documents. | None | 490.2 |
| 19 | Not found in the documents. | None | 468.1 |
| 20 | Not found in the documents. | None | 439.6 |
