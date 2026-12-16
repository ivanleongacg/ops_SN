# gs_margin

Reads the GS prior-day futures statements (PDF) and estimates initial margin per contract for the
non-Japanese futures. The PDFs carry a text layer, so `pdftotext -table` (xpdf, ships with Git for
Windows under `mingw64\bin`) is used instead of OCR.

All outputs hold real account figures. Write them under `private_data\`, which git ignores.

The scripts read a private config, `private_data\position_futures\gs_margin_config.json` (or the path in
`GS_MARGIN_CONFIG`): product-to-exchange map, residual product, markup multipliers and the findings text for
the review workbook. It is not in git; ask the S_N team for a copy.

| Script | What it does | Output (in `--out-dir`) |
|---|---|---|
| `parse_gs_statements.py` | Parses every statement: balance summary per currency column, contract blocks, lots | `gs_summary.csv`, `gs_blocks.csv`, `gs_lots.csv`, `gs_parse_log.csv` |
| `qa_parse.py` | Parse checks; prints counts only | none |
| `estimate_rates.py` | Implied initial margin per contract from accounts holding one product per currency column; daily rate per product from accounts holding it alone on its exchange | `gs_rate_obs_single_product.csv`, `gs_rate_daily_standalone.csv` |
| `check_fifo.py` | Checks that closed lots are the oldest ones; counts long and short lots open at once | none |
| `common.py` | Shared loading: latest file per statement date, positions, margin, FX | none |
| `model_margin.py` | Daily rate per product, SGX offset and column split, ICE rate from the residual, account-level check, per-instrument allocation | `gs_rate_daily_filled.csv`, `gs_instrument_margin.csv`, `gs_account_model_check.csv` |
| `build_review_xlsx.py` | Excel review: aggregate workbook (no account data, committable) and account-level detail workbook (private) | `docs\reports\gs_margin_review_<date>.xlsx`, `gs_margin_review_detail.xlsx` |
| `compare_marginresult.py` | GS JPY OSE margin vs the MarginResult files (args: parsed dir, MarginResult dir, custodian mapping csv) | `gs_vs_marginresult.csv` |

```
set PDFTOTEXT=C:\Users\<you>\AppData\Local\Programs\Git\mingw64\bin\pdftotext.exe
python tools\gs_margin\parse_gs_statements.py --pdf-dir private_data\position_futures\GS_fut_statements --out-dir private_data\position_futures\gs_statement_parsed --pdftotext %PDFTOTEXT%
python tools\gs_margin\qa_parse.py      private_data\position_futures\gs_statement_parsed
python tools\gs_margin\estimate_rates.py private_data\position_futures\gs_statement_parsed
python tools\gs_margin\check_fifo.py    private_data\position_futures\gs_statement_parsed
cd tools\gs_margin && python model_margin.py ..\..\private_data\position_futures\gs_statement_parsed
```

Method and next steps: `docs\To_Do_List\4_ocr_margin_notes.md`. Figures: `private_data\position_futures\gs_statement_parsed\FINDINGS.md`.
