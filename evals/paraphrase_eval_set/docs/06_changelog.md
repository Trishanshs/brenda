# Borealis API — Release History
## Version 4.2 (15 May 2026)
- Increased default rate limit from 120 requests per minute to 300 requests per minute.
- Deprecated legacy SHA-1 webhook signatures in favor of HMAC-SHA256.
- Reduced maximum upload payload size from 50 MB to 25 MB for synchronous endpoints.

## Version 4.1 (10 January 2026)
- Added pagination cursor support to /v2/invoices.
- Extended OAuth access token lifetime from 15 minutes to 45 minutes.
- Removed XML response format from all billing endpoints.