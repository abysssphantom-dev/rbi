from __future__ import annotations

import io
import re
import zipfile
from typing import Any


def _xml_esc(val: Any) -> str:
    return (
        str("" if val is None else val)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _safe_cell_text(val: Any) -> str:
    s = "" if val is None else str(val)
    if re.match(r"^[=+\-@\t\r]", s):
        return f"'{s}"
    return s


def _col_letter(index_zero_based: int) -> str:
    n = index_zero_based + 1
    out = ""
    while n > 0:
        rem = (n - 1) % 26
        out = chr(65 + rem) + out
        n = (n - 1) // 26
    return out


def _inline_str_cell(ref: str, text: str, style_idx: int) -> str:
    return f'<c r="{ref}" t="inlineStr" s="{style_idx}"><is><t xml:space="preserve">{_xml_esc(text)}</t></is></c>'


def _num_cell(ref: str, num: int | float, style_idx: int) -> str:
    return f'<c r="{ref}" s="{style_idx}"><v>{num}</v></c>'


def build_xlsx_bytes(
    sheet_name: str,
    title: str,
    headers: list[str],
    rows: list[list[Any]],
    subtitle: str = "",
    footer_note: str = "",
) -> bytes:
    safe_sheet = re.sub(r"[\\/?*\[\]:]", "", sheet_name)[:31] or "Report"
    col_count = max(len(headers), 1)

    widths = [max(len(str(h)) + 4, 10) for h in headers]
    for r in rows:
        for idx, cell in enumerate(r):
            if idx < len(widths):
                length = len(str("" if cell is None else cell)) + 3
                if length > widths[idx]:
                    widths[idx] = min(length, 46)

    row_xmls: list[str] = []
    row_num = 1
    row_xmls.append(f'<row r="{row_num}" ht="24" customHeight="1">{_inline_str_cell(f"A{row_num}", title, 1)}</row>')
    row_num += 1

    if subtitle:
        row_xmls.append(
            f'<row r="{row_num}" ht="18" customHeight="1">{_inline_str_cell(f"A{row_num}", subtitle, 2)}</row>'
        )
        row_num += 1

    row_num += 1

    header_cells = "".join(
        _inline_str_cell(f"{_col_letter(idx)}{row_num}", _safe_cell_text(h), 3) for idx, h in enumerate(headers)
    )
    row_xmls.append(f'<row r="{row_num}" ht="22" customHeight="1">{header_cells}</row>')
    row_num += 1

    for r in rows:
        cells: list[str] = []
        for idx in range(len(headers)):
            raw = r[idx] if idx < len(r) else ""
            ref = f"{_col_letter(idx)}{row_num}"
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                cells.append(_num_cell(ref, raw, 4))
            else:
                cells.append(_inline_str_cell(ref, _safe_cell_text(raw), 4))
        row_xmls.append(f'<row r="{row_num}">{"".join(cells)}</row>')
        row_num += 1

    if footer_note:
        row_num += 1
        row_xmls.append(f'<row r="{row_num}">{_inline_str_cell(f"A{row_num}", _safe_cell_text(footer_note), 2)}</row>')

    cols_xml = "".join(
        f'<col min="{idx + 1}" max="{idx + 1}" width="{w}" customWidth="1"/>' for idx, w in enumerate(widths)
    )
    last_col = _col_letter(col_count - 1)
    merges = [f'<mergeCell ref="A1:{last_col}1"/>']
    if subtitle:
        merges.append(f'<mergeCell ref="A2:{last_col}2"/>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(row_xmls)}</sheetData>'
        f'<mergeCells count="{len(merges)}">{"".join(merges)}</mergeCells>'
        "</worksheet>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="4">'
        '<font><sz val="10"/><name val="Calibri"/></font>'
        '<font><b/><sz val="13"/><color rgb="FF0C4A6E"/><name val="Calibri"/></font>'
        '<font><i/><sz val="10"/><color rgb="FF475569"/><name val="Calibri"/></font>'
        '<font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFB7D8A8"/><bgColor indexed="64"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        "<border>"
        '<left style="thin"><color rgb="FF334155"/></left>'
        '<right style="thin"><color rgb="FF334155"/></right>'
        '<top style="thin"><color rgb="FF334155"/></top>'
        '<bottom style="thin"><color rgb="FF334155"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="5">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '<xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>'
        "</cellXfs>"
        "</styleSheet>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<sheets>"
        f'<sheet name="{_xml_esc(safe_sheet)}" sheetId="1" r:id="rId1"/>'
        "</sheets>"
        "</workbook>"
    )

    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()
