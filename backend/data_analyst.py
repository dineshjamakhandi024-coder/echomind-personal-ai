"""EchoMind AI — Local Data Analysis Engine (CSV & Excel Inspection, Stats, Charts, Controlled Python)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any
import uuid

import numpy as np

from . import code_assistant, config, ollama_client, rag


DATASETS_DIR = config.DATA_DIR / "analysis_datasets"
ARTIFACTS_DIR = config.DATA_DIR / "analysis_artifacts"
DATASETS_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


class DataAnalysisError(RuntimeError):
    """Raised when dataset loading, analysis, charting, or report export fails."""


def _safe_user_dir(base: Path, user_id: str) -> Path:
    safe_uid = re.sub(r"[^A-Za-z0-9_-]", "", str(user_id or "user"))[:40] or "user"
    d = base / safe_uid
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_dataframe(file_path: Path):
    try:
        import pandas as pd  # type: ignore
    except ImportError as exc:
        raise DataAnalysisError(
            "pandas is required for advanced data analysis. Run `pip install pandas matplotlib` while online."
        ) from exc

    ext = file_path.suffix.lower()
    if ext == ".csv":
        try:
            return pd.read_csv(file_path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(file_path, encoding="latin-1")
    if ext == ".xlsx":
        return pd.read_excel(file_path)
    raise DataAnalysisError(f"Unsupported dataset format '{ext}'. Upload CSV or XLSX.")


def _dataset_meta_path(user_id: str) -> Path:
    return _safe_user_dir(DATASETS_DIR, user_id) / "index.json"


def _read_dataset_index(user_id: str) -> list[dict[str, Any]]:
    idx_path = _dataset_meta_path(user_id)
    if not idx_path.is_file():
        return []
    try:
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write_dataset_index(user_id: str, items: list[dict[str, Any]]) -> None:
    _dataset_meta_path(user_id).write_text(json.dumps(items, indent=2), encoding="utf-8")


def list_user_datasets(user_id: str) -> list[dict[str, Any]]:
    items = _read_dataset_index(user_id)
    return [it for it in items if Path(str(it.get("path") or "")).is_file()]


def save_uploaded_dataset_sync(user_id: str, filename: str, raw_bytes: bytes) -> dict[str, Any]:
    clean_name = Path(filename or "").name.strip()
    ext = Path(clean_name).suffix.lower()
    if ext not in (".csv", ".xlsx"):
        raise DataAnalysisError("Upload a .csv or .xlsx dataset for data analysis.")
    if not raw_bytes:
        raise DataAnalysisError("Uploaded dataset is empty.")
    if len(raw_bytes) > 15 * 1024 * 1024:
        raise DataAnalysisError("Dataset exceeds 15 MB hardware limit for 8 GB RAM safety.")

    ds_id = f"ds_{uuid.uuid4().hex[:12]}"
    user_dir = _safe_user_dir(DATASETS_DIR, user_id)
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(clean_name).stem)[:48] or "dataset"
    out_path = (user_dir / f"{safe_stem}_{ds_id}{ext}").resolve()
    if not out_path.is_relative_to(user_dir.resolve()):
        raise DataAnalysisError("Invalid dataset filename.")

    out_path.write_bytes(raw_bytes)
    try:
        inspection = inspect_dataset_file_sync(out_path)
    except Exception:
        out_path.unlink(missing_ok=True)
        raise

    record = {
        "id": ds_id,
        "filename": clean_name,
        "ext": ext,
        "path": str(out_path),
        "fileSize": len(raw_bytes),
        "rows": inspection["rows"],
        "columns": inspection["columns"],
        "createdAt": int(datetime.now().timestamp() * 1000),
    }
    items = [it for it in list_user_datasets(user_id) if it["id"] != ds_id]
    items.insert(0, record)
    _write_dataset_index(user_id, items[:25])
    return {"dataset": record, "inspection": inspection}


def _get_dataset_path(user_id: str, dataset_id: str) -> tuple[dict[str, Any], Path]:
    items = list_user_datasets(user_id)
    rec = next((it for it in items if it["id"] == dataset_id), None)
    if not rec:
        raise DataAnalysisError("Dataset not found for current user.")
    p = Path(rec["path"]).resolve()
    user_dir = _safe_user_dir(DATASETS_DIR, user_id).resolve()
    if not p.is_relative_to(user_dir) or not p.is_file():
        raise DataAnalysisError("Dataset file missing on disk.")
    return rec, p


def delete_user_dataset(user_id: str, dataset_id: str) -> bool:
    items = list_user_datasets(user_id)
    target = next((it for it in items if it["id"] == dataset_id), None)
    if not target:
        return False
    p = Path(str(target.get("path") or ""))
    if p.is_file():
        p.unlink(missing_ok=True)
    _write_dataset_index(user_id, [it for it in items if it["id"] != dataset_id])
    return True


def inspect_dataset_file_sync(file_path: Path) -> dict[str, Any]:
    df = _load_dataframe(file_path)
    n_rows, n_cols = int(df.shape[0]), int(df.shape[1])

    col_info: list[dict[str, Any]] = []
    numeric_cols: list[str] = []
    missing_total = 0
    for col in df.columns:
        ser = df[col]
        null_cnt = int(ser.isna().sum())
        missing_total += null_cnt
        is_num = bool(np.issubdtype(ser.dtype, np.number))
        if is_num:
            numeric_cols.append(str(col))
        entry: dict[str, Any] = {
            "name": str(col),
            "dtype": str(ser.dtype),
            "isNumeric": is_num,
            "missing": null_cnt,
            "missingPct": round((null_cnt / max(1, n_rows)) * 100, 1),
            "unique": int(ser.nunique(dropna=True)),
        }
        if is_num and ser.dropna().shape[0] > 0:
            clean_s = ser.dropna()
            entry["min"] = round(float(clean_s.min()), 4)
            entry["max"] = round(float(clean_s.max()), 4)
            entry["mean"] = round(float(clean_s.mean()), 4)
            entry["median"] = round(float(clean_s.median()), 4)
            entry["std"] = round(float(clean_s.std()), 4) if clean_s.shape[0] > 1 else 0.0
            entry["sum"] = round(float(clean_s.sum()), 4)
        col_info.append(entry)

    # Trend slopes across numeric columns (row index order)
    trends: list[dict[str, Any]] = []
    for nc in numeric_cols[:6]:
        vals = df[nc].dropna().to_numpy(dtype=float)
        if len(vals) >= 3:
            x = np.arange(len(vals), dtype=float)
            slope = float(np.polyfit(x, vals, 1)[0])
            direction = "upward" if slope > 1e-6 else ("downward" if slope < -1e-6 else "flat")
            trends.append({"column": nc, "slope": round(slope, 4), "direction": direction})

    preview_df = df.head(12).fillna("")
    preview_rows = [[str(v) for v in row] for row in preview_df.values.tolist()]

    return {
        "rows": n_rows,
        "columns": n_cols,
        "duplicateRows": int(df.duplicated().sum()),
        "missingTotal": missing_total,
        "numericColumns": numeric_cols,
        "columnProfiles": col_info,
        "trends": trends,
        "headers": [str(c) for c in df.columns],
        "previewRows": preview_rows,
    }


def inspect_dataset_sync(user_id: str, dataset_id: str) -> dict[str, Any]:
    rec, p = _get_dataset_path(user_id, dataset_id)
    info = inspect_dataset_file_sync(p)
    return {"dataset": rec, "inspection": info}


def transform_dataset_sync(
    user_id: str,
    dataset_id: str,
    *,
    action: str,
    fill_strategy: str = "median",
    filter_col: str = "",
    filter_op: str = "contains",
    filter_val: str = "",
    group_col: str = "",
    agg_col: str = "",
    agg_func: str = "mean",
) -> dict[str, Any]:
    rec, p = _get_dataset_path(user_id, dataset_id)
    df = _load_dataframe(p)

    summary_note = ""
    if action == "clean":
        before_rows = int(df.shape[0])
        before_nulls = int(df.isna().sum().sum())
        df = df.drop_duplicates()
        for c in df.columns:
            if np.issubdtype(df[c].dtype, np.number):
                if fill_strategy == "zero":
                    df[c] = df[c].fillna(0)
                elif fill_strategy == "mean":
                    df[c] = df[c].fillna(df[c].mean() if df[c].notna().any() else 0)
                else:
                    df[c] = df[c].fillna(df[c].median() if df[c].notna().any() else 0)
            else:
                df[c] = df[c].astype(str).replace({"nan": "", "None": ""}).str.strip()
        summary_note = f"Cleaned dataset ({before_rows} -> {df.shape[0]} unique rows; imputed {before_nulls} missing numeric cells with {fill_strategy})."
    elif action == "filter":
        if filter_col not in df.columns:
            raise DataAnalysisError(f"Column '{filter_col}' not found in dataset.")
        ser = df[filter_col]
        if filter_op in (">", ">=", "<", "<=", "=="):
            try:
                num_val = float(filter_val)
                s_num = ser.astype(float)
                if filter_op == ">":
                    df = df[s_num > num_val]
                elif filter_op == ">=":
                    df = df[s_num >= num_val]
                elif filter_op == "<":
                    df = df[s_num < num_val]
                elif filter_op == "<=":
                    df = df[s_num <= num_val]
                else:
                    df = df[s_num == num_val]
            except ValueError:
                df = df[ser.astype(str).str.lower() == filter_val.strip().lower()]
        else:
            df = df[ser.astype(str).str.contains(filter_val.strip(), case=False, na=False)]
        summary_note = f"Filtered {filter_col} {filter_op} '{filter_val}' -> {df.shape[0]} matching row(s)."
    elif action == "group":
        if group_col not in df.columns or agg_col not in df.columns:
            raise DataAnalysisError("Select valid Group By and Value columns.")
        fn = agg_func if agg_func in ("sum", "mean", "count", "min", "max") else "mean"
        grouped = getattr(df.groupby(group_col, dropna=False)[agg_col], fn)().reset_index()
        df = grouped
        summary_note = f"Grouped by '{group_col}' computing {fn}('{agg_col}') ({df.shape[0]} groups)."
    else:
        raise DataAnalysisError("Unknown transformation action.")

    # Save result CSV artifact safely for download (and optionally save cleaned dataset)
    art_dir = _safe_user_dir(ARTIFACTS_DIR, user_id)
    art_name = f"{action}_{uuid.uuid4().hex[:10]}.csv"
    art_path = (art_dir / art_name).resolve()
    df.to_csv(art_path, index=False, encoding="utf-8-sig")

    preview_df = df.head(20).fillna("")
    return {
        "summary": summary_note,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "headers": [str(c) for c in df.columns],
        "previewRows": [[str(v) for v in row] for row in preview_df.values.tolist()],
        "artifactUrl": f"/api/data/artifacts/{art_name}",
        "artifactFilename": f"{Path(rec['filename']).stem}_{action}.csv",
    }


def generate_chart_sync(
    user_id: str,
    dataset_id: str,
    *,
    chart_type: str = "bar",
    x_col: str = "",
    y_col: str = "",
) -> dict[str, Any]:
    rec, p = _get_dataset_path(user_id, dataset_id)
    df = _load_dataframe(p)
    try:
        import matplotlib  # type: ignore
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError as exc:
        raise DataAnalysisError("matplotlib is required for chart generation. Run `pip install matplotlib`.") from exc

    numeric_cols = [str(c) for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    if not numeric_cols:
        raise DataAnalysisError("Dataset needs at least one numeric column to plot charts.")

    chosen_y = y_col if y_col in df.columns else numeric_cols[0]
    chosen_x = x_col if x_col in df.columns else str(df.columns[0])

    fig, ax = plt.subplots(figsize=(7.6, 4.4), dpi=130)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")
    ax.tick_params(colors="#cbd5e1", labelsize=9)
    for spine in ax.spines.values():
        spine.set_color("#475569")

    ctype = (chart_type or "bar").lower()
    if ctype == "hist":
        vals = df[chosen_y].dropna()
        ax.hist(vals, bins=min(20, max(5, len(vals) // 3)), color="#38bdf8", edgecolor="#0f172a")
        ax.set_title(f"Distribution of {chosen_y}", color="#f8fafc", fontsize=12)
        ax.set_xlabel(chosen_y, color="#cbd5e1")
        ax.set_ylabel("Frequency", color="#cbd5e1")
    elif ctype == "scatter":
        other_x = x_col if (x_col in numeric_cols and x_col != chosen_y) else (numeric_cols[1] if len(numeric_cols) > 1 else chosen_y)
        ax.scatter(df[other_x], df[chosen_y], color="#38bdf8", alpha=0.8)
        ax.set_title(f"{chosen_y} vs {other_x}", color="#f8fafc", fontsize=12)
        ax.set_xlabel(other_x, color="#cbd5e1")
        ax.set_ylabel(chosen_y, color="#cbd5e1")
    elif ctype == "line":
        sub = df[[chosen_x, chosen_y]].dropna().head(40)
        ax.plot(sub[chosen_x].astype(str), sub[chosen_y].astype(float), marker="o", color="#38bdf8", linewidth=2)
        ax.set_title(f"{chosen_y} Trend by {chosen_x}", color="#f8fafc", fontsize=12)
        ax.tick_params(axis="x", rotation=35)
    elif ctype == "pie":
        sub = df.groupby(chosen_x)[chosen_y].sum().nlargest(8)
        ax.pie(sub.values, labels=[str(k)[:18] for k in sub.index], autopct="%1.1f%%", textprops={"color": "#f8fafc", "fontsize": 8.5})
        ax.set_title(f"{chosen_y} Share by {chosen_x}", color="#f8fafc", fontsize=12)
    else:
        sub = df.groupby(chosen_x)[chosen_y].mean().nlargest(14)
        ax.bar([str(k)[:18] for k in sub.index], sub.values, color="#38bdf8")
        ax.set_title(f"Average {chosen_y} by {chosen_x}", color="#f8fafc", fontsize=12)
        ax.tick_params(axis="x", rotation=35)

    plt.tight_layout()
    art_dir = _safe_user_dir(ARTIFACTS_DIR, user_id)
    chart_name = f"chart_{uuid.uuid4().hex[:10]}.png"
    chart_path = (art_dir / chart_name).resolve()
    fig.savefig(chart_path, facecolor=fig.get_facecolor())
    plt.close(fig)

    return {
        "chartUrl": f"/api/data/artifacts/{chart_name}",
        "chartFilename": f"{Path(rec['filename']).stem}_{ctype}.png",
        "title": f"{ctype.capitalize()} Chart — {chosen_y}",
    }


def export_analysis_pdf_sync(user_id: str, dataset_id: str, ai_notes: str = "") -> dict[str, Any]:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise DataAnalysisError("reportlab is required to export PDF analysis reports.") from exc

    from xml.sax.saxutils import escape as xml_escape

    rec, p = _get_dataset_path(user_id, dataset_id)
    info = inspect_dataset_file_sync(p)

    art_dir = _safe_user_dir(ARTIFACTS_DIR, user_id)
    rep_name = f"report_{uuid.uuid4().hex[:10]}.pdf"
    rep_path = (art_dir / rep_name).resolve()

    doc = SimpleDocTemplate(str(rep_path), pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch, topMargin=0.75 * inch, bottomMargin=0.75 * inch)
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("DataRepTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=19, textColor=colors.HexColor("#0f172a"), spaceAfter=8)
    h2_st = ParagraphStyle("DataRepH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, textColor=colors.HexColor("#1d4ed8"), spaceBefore=10, spaceAfter=5)
    body_st = ParagraphStyle("DataRepBody", parent=styles["BodyText"], fontSize=10, leading=14, textColor=colors.HexColor("#1e293b"), spaceAfter=4)

    story: list[Any] = [
        Paragraph(f"Data Analysis Report: {xml_escape(rec['filename'])}", title_st),
        Paragraph(
            f"<b>Rows:</b> {info['rows']} &bull; <b>Columns:</b> {info['columns']} &bull; "
            f"<b>Missing Cells:</b> {info['missingTotal']} &bull; <b>Duplicates:</b> {info['duplicateRows']}",
            body_st,
        ),
        Spacer(1, 0.1 * inch),
        Paragraph("Column Statistical Summary", h2_st),
    ]

    tbl_rows = [["Column", "Type", "Missing", "Unique", "Mean", "Min", "Max"]]
    for cp in info["columnProfiles"][:35]:
        tbl_rows.append([
            str(cp["name"])[:20],
            str(cp["dtype"])[:12],
            f"{cp['missing']} ({cp['missingPct']}%)",
            str(cp["unique"]),
            str(cp.get("mean", "-")),
            str(cp.get("min", "-")),
            str(cp.get("max", "-")),
        ])
    tbl = Table(tbl_rows, colWidths=[1.4 * inch, 0.9 * inch, 1.0 * inch, 0.7 * inch, 1.0 * inch, 1.0 * inch, 1.0 * inch], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)

    if info.get("trends"):
        story.append(Paragraph("Numeric Trend Slopes", h2_st))
        for tr in info["trends"]:
            story.append(Paragraph(f"&bull; <b>{xml_escape(tr['column'])}:</b> {tr['direction']} (slope {tr['slope']})", body_st))

    if ai_notes.strip():
        story.append(Paragraph("Local AI Insights", h2_st))
        for ln in ai_notes.splitlines():
            if ln.strip():
                story.append(Paragraph(xml_escape(ln.strip()), body_st))

    doc.build(story)
    return {"reportUrl": f"/api/data/artifacts/{rep_name}", "reportFilename": f"{Path(rec['filename']).stem}_Analysis_Report.pdf"}


def _execute_controlled_df_script_sync(script_code: str, data_file: Path) -> dict[str, Any]:
    """Run AST-validated pandas/numpy snippet in an isolated subprocess reading a copy of the dataset."""
    ok, reason = code_assistant.validate_safe_python_ast(script_code, extra_allowed_modules={"pandas", "numpy"})
    if not ok:
        return {"ok": False, "stdout": "", "stderr": reason}

    ext = data_file.suffix.lower()
    with tempfile.TemporaryDirectory(prefix="echomind_df_sandbox_") as tmpdir:
        tmp_path = Path(tmpdir)
        local_copy = tmp_path / f"input{ext}"
        local_copy.write_bytes(data_file.read_bytes())
        (tmp_path / "user_df_code.py").write_text(script_code, encoding="utf-8")

        loader = f"pd.read_csv({repr(local_copy.name)})" if ext == ".csv" else f"pd.read_excel({repr(local_copy.name)})"
        runner = (
            "import builtins as _b, math, numpy as np, pandas as pd\n"
            "_SAFE = {k: getattr(_b, k) for k in ('abs','all','any','bool','dict','enumerate','filter','float','int','len','list','map','max','min','print','range','round','set','sorted','str','sum','tuple','zip') if hasattr(_b, k)}\n"
            "def _gimp(name, globals=None, locals=None, fromlist=(), level=0):\n"
            "    if name.split('.')[0] not in {'pandas','numpy','math','statistics','re','json','datetime'}:\n"
            "        raise ImportError(f'Blocked: {name}')\n"
            "    return _b.__import__(name, globals, locals, fromlist, level)\n"
            "_SAFE['__import__'] = _gimp\n"
            f"df = {loader}\n"
            "with _b.open('user_df_code.py', 'r', encoding='utf-8') as f:\n"
            "    src = f.read()\n"
            "ns = {'__name__': '__main__', '__builtins__': _SAFE, 'df': df, 'pd': pd, 'np': np, 'math': math}\n"
            "exec(compile(src, 'analysis.py', 'exec'), ns)\n"
        )
        (tmp_path / "_df_runner.py").write_text(runner, encoding="utf-8")
        try:
            res = subprocess.run(
                [sys.executable, "-I", "_df_runner.py"],
                cwd=str(tmp_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"},
                check=False,
            )
            return {
                "ok": res.returncode == 0,
                "stdout": (res.stdout or "")[:14000],
                "stderr": (res.stderr or "")[:6000],
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "stdout": "", "stderr": "Data script timed out after 8s."}


async def ask_dataset_with_ollama(
    user_id: str,
    dataset_id: str,
    question: str,
    target_model: str,
) -> dict[str, Any]:
    rec, data_path = _get_dataset_path(user_id, dataset_id)
    info = await asyncio.to_thread(inspect_dataset_file_sync, data_path)

    schema_summary = (
        f"Dataset: {rec['filename']} ({info['rows']} rows x {info['columns']} cols)\n"
        f"Columns: {', '.join(c['name'] + ' (' + c['dtype'] + ')' for c in info['columnProfiles'])}\n"
        f"Sample rows: {json.dumps(info['previewRows'][:4])}"
    )

    code_sys = (
        "You are EchoMind Data Analyst. Write ONLY a short, safe Python snippet using pre-loaded `df` (pandas DataFrame) and `np` to compute the answer and `print(...)` the result.\n"
        "NEVER import os, sys, subprocess, or open files. Output ONLY ```python ... ```."
    )
    res_code = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": code_sys}, {"role": "user", "content": f"{schema_summary}\n\nQuestion: {question}"}],
        target_model,
        num_predict=450,
        temperature=0.15,
    )
    raw_code = res_code["reply"].strip()
    m = re.search(r"```(?:python)?\s*([\s\S]*?)```", raw_code, flags=re.IGNORECASE)
    py_code = (m.group(1) if m else raw_code).strip()

    exec_res = await asyncio.to_thread(_execute_controlled_df_script_sync, py_code, data_path)

    explain_sys = (
        "You are EchoMind Data Analyst. Summarize the dataset results clearly and accurately based ONLY on the schema and executed calculation output below."
    )
    explain_user = (
        f"{schema_summary}\n\nQuestion: {question}\n\n"
        f"Computed Output:\n{exec_res['stdout'] or exec_res['stderr'] or '(no printed output)'}"
    )
    ans = await ollama_client.generate_chat_reply(
        [{"role": "system", "content": explain_sys}, {"role": "user", "content": explain_user}],
        target_model,
        num_predict=600,
        temperature=0.2,
    )
    return {
        "answer": ans["reply"],
        "generatedCode": py_code,
        "execution": exec_res,
        "model": ans["model"],
    }
