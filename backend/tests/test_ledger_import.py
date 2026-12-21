"""Tests for unified Ledger spreadsheet import (/api/ledger/import/preview & /api/ledger/import)."""
from __future__ import annotations

import io
import time

import openpyxl
import pytest
from fastapi.testclient import TestClient

from core.ledger_importer import sanitize_headers, sanitize_identifier
from main import create_app
from runtime import get_runtime


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


def _make_xlsx_bytes(sheets: dict[str, list[list[object]]]) -> bytes:
    wb = openpyxl.Workbook()
    first = True
    for name, rows in sheets.items():
        ws = wb.active if first else wb.create_sheet(title=name)
        ws.title = name
        first = False
        for r in rows:
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_sanitizer_and_header_deduplication():
    assert sanitize_identifier("Q4 Revenue! (2026) -- Summary") == "q4_revenue_2026_summary"
    assert sanitize_identifier("123_sales") == "t_123_sales"
    assert len(sanitize_identifier("a" * 100)) == 64

    cols = sanitize_headers(["Total", "", "Total", "Total; DROP TABLE x;--"])
    assert [c["name"] for c in cols] == ["total", "col_2", "total_1", "total_drop_table_x"]
    assert cols[1]["title"] == "col_2"


def test_csv_bom_trailing_empty_and_export_neutralization(client: TestClient):
    csv_bytes = "\ufeffMonth,Revenue,Formula\nOct,42000,=CMD()\nNov,48500,+100\n,,\n  ,  , \n".encode("utf-8")

    pv = client.post(
        "/api/ledger/import/preview",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
    )
    assert pv.status_code == 200
    body = pv.json()
    assert body["suggested_table_name"] == "sales"
    assert body["row_count"] == 2
    assert body["headers"] == ["Month", "Revenue", "Formula"]
    assert body["table_exists"] is False

    imp = client.post(
        "/api/ledger/import",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
        data={"brain_doc_id": "doc_abc123"},
    )
    assert imp.status_code == 200
    res = imp.json()
    assert res["table_name"] == "sales"
    assert res["row_count"] == 2
    tid = res["table_id"]

    # Verify ledger_sheets metadata & Sovereign view
    rt = get_runtime()
    conn = rt.db._raw_conn()
    meta = conn.execute("SELECT * FROM ledger_sheets WHERE table_name='sales'").fetchone()
    view_rows = conn.execute("SELECT month, revenue FROM v_sales ORDER BY row_order").fetchall()
    conn.close()
    assert meta is not None
    assert meta["brain_doc_id"] == "doc_abc123"
    assert meta["row_count"] == 2
    assert meta["col_count"] == 3
    assert len(view_rows) == 2

    # CSV export neutralizes leading formula characters
    exp = client.get(f"/api/sovereign/tables/{tid}/export-csv")
    assert exp.status_code == 200
    assert "'=CMD()" in exp.text
    assert "'+100" in exp.text


def test_multisheet_xlsx_and_conflict_modes(client: TestClient):
    xlsx = _make_xlsx_bytes({
        "Summary": [["Month", "Revenue"], ["Oct", 42000], ["Nov", 48500]],
        "Raw Data": [["ID", "Note"], [1, "Alpha"]],
    })

    pv = client.post(
        "/api/ledger/import/preview",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Raw Data"},
    )
    assert pv.status_code == 200
    assert pv.json()["sheets"] == ["Summary", "Raw Data"]
    assert pv.json()["selected_sheet"] == "Raw Data"
    assert pv.json()["suggested_table_name"] == "q4_revenue_raw_data"

    # First import of Summary
    r1 = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Summary"},
    )
    assert r1.status_code == 200
    assert r1.json()["table_name"] == "q4_revenue_summary"

    # Conflict error (409)
    r_err = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Summary", "conflict_mode": "error"},
    )
    assert r_err.status_code == 409

    # Conflict rename
    r_ren = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Summary", "conflict_mode": "rename"},
    )
    assert r_ren.status_code == 200
    assert r_ren.json()["table_name"] == "q4_revenue_summary_1"

    # Conflict append (matching headers)
    r_app = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Summary", "conflict_mode": "append"},
    )
    assert r_app.status_code == 200
    data_after_append = client.get(f"/api/sovereign/tables/{r1.json()['table_id']}/data").json()
    assert len(data_after_append["data"]) == 4

    # Conflict append (mismatched headers -> 400)
    r_bad_app = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Raw Data", "table_name": "q4_revenue_summary", "conflict_mode": "append"},
    )
    assert r_bad_app.status_code == 400

    # Conflict replace
    r_rep = client.post(
        "/api/ledger/import",
        files={"file": ("q4_revenue.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"sheet_name": "Summary", "conflict_mode": "replace"},
    )
    assert r_rep.status_code == 200
    data_after_rep = client.get(f"/api/sovereign/tables/{r_rep.json()['table_id']}/data").json()
    assert len(data_after_rep["data"]) == 2


def test_edge_cases_header_only_bad_ext_and_size_limit(client: TestClient, monkeypatch):
    # Header-only CSV
    r_hdr = client.post(
        "/api/ledger/import",
        files={"file": ("empty_rows.csv", b"ColA,ColB\n", "text/csv")},
    )
    assert r_hdr.status_code == 200
    assert r_hdr.json()["row_count"] == 0

    # Completely empty CSV -> 400
    r_empty = client.post(
        "/api/ledger/import/preview",
        files={"file": ("blank.csv", b"\n\n", "text/csv")},
    )
    assert r_empty.status_code == 400

    # Unsupported extension -> 400
    r_ext = client.post(
        "/api/ledger/import/preview",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert r_ext.status_code == 400

    # Size limit -> 413
    monkeypatch.setenv("LEDGER_IMPORT_MAX_BYTES", "1024")
    r_big = client.post(
        "/api/ledger/import/preview",
        files={"file": ("big.csv", b"A,B\n" + b"1,2\n" * 500, "text/csv")},
    )
    assert r_big.status_code == 413


def test_large_xlsx_10k_rows_latency(client: TestClient):
    rows = [["ID", "Name", "Amount", "Region"]] + [
        [i, f"Item {i}", i * 10, "IN"] for i in range(10000)
    ]
    xlsx = _make_xlsx_bytes({"Big": rows})
    t0 = time.perf_counter()
    res = client.post(
        "/api/ledger/import",
        files={"file": ("big_10k.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    elapsed = time.perf_counter() - t0
    assert res.status_code == 200
    assert res.json()["row_count"] == 10000
    assert elapsed < 2.5, f"10k-row import took {elapsed:.2f}s"
