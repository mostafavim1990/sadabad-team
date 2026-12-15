#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""استخراج اطلاعات پروژه ویلایی ارکیده از فایل اکسل و تولید data.json.

اجرا در پوشه همین فایل:
    python extract_data.py
یا:
    python extract_data.py orkide.xlsm data.json
نیازمندی: pip install openpyxl
"""
from openpyxl import load_workbook
from pathlib import Path
from datetime import date, datetime
import json, sys

BASE = Path(__file__).resolve().parent

def clean(v):
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime('%Y-%m-%d')
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v

def number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def sum_numbers(values):
    return sum(v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool))

def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / 'orkide.xlsm'
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else BASE / 'data.json'
    if not source.is_absolute():
        source = (Path.cwd() / source).resolve() if len(sys.argv) > 1 else source.resolve()
    if not output.is_absolute():
        output = (Path.cwd() / output).resolve() if len(sys.argv) > 2 else output.resolve()
    if not source.exists():
        raise SystemExit(f'فایل اکسل پیدا نشد: {source}')

    # data_only=True یعنی مقدار ذخیره‌شده فرمول‌ها خوانده می‌شود؛ اکسل باید قبلاً محاسبه و ذخیره شده باشد.
    wb = load_workbook(source, data_only=True, read_only=False)
    ws1, ws2, ws6 = wb['Sheet1'], wb['Sheet2'], wb['Sheet6']

    # Sheet1: فقط ردیف‌هایی که واقعاً اطلاعات معامله/هزینه دارند؛ یادداشت‌های تنها، هزینه محسوب نمی‌شوند.
    expenses = []
    for r in range(4, ws1.max_row + 1):
        vals = [clean(ws1.cell(r, c).value) for c in range(1, 10)]
        if not any(vals[c] is not None for c in range(1, 8)):  # B تا H؛ ستون A به‌تنهایی کافی نیست
            continue
        if vals[1] is None and vals[2] is None:
            continue
        expenses.append({
            'row': vals[0] if vals[0] is not None else r - 3,
            'category': vals[1], 'item': vals[2], 'description': vals[3],
            'payment_type': vals[4], 'payment_date': vals[5], 'payer': vals[6],
            'amount': number(ws1.cell(r, 8).value), 'note': vals[8]
        })

    # Sheet6: فهرست آیتم‌های برآورد (ستون E) و مقادیر سه‌گانه A/B/C.
    budget = []
    for r in range(3, ws6.max_row + 1):
        item = clean(ws6.cell(r, 5).value)
        if not item:
            continue
        budget.append({
            'row': clean(ws6.cell(r, 6).value) if clean(ws6.cell(r, 6).value) is not None else r - 2,
            'item': item,
            'actual': number(ws6.cell(r, 1).value),
            'initial_estimate': number(ws6.cell(r, 2).value),
            'updated_estimate': number(ws6.cell(r, 3).value),
            'description': clean(ws6.cell(r, 4).value)
        })

    # Sheet2: اطلاعات قرارداد در ستون E و برچسب‌های متناظر در ستون F.
    buyer = {
        'buyer_label': clean(ws2['A1'].value),
        'deal_date': clean(ws2['E2'].value),
        'unit': clean(ws2['E3'].value),
        'area': number(ws2['E4'].value),
        'contract_type': clean(ws2['E5'].value),
        'total_price': number(ws2['E6'].value),
        'price_per_sqm': number(ws2['E7'].value),
        'name': clean(ws2['E8'].value),
        'payments': []
    }
    for r in range(4, 16):
        dt, amount, note = clean(ws2.cell(r, 2).value), number(ws2.cell(r, 3).value), clean(ws2.cell(r, 4).value)
        if dt is not None or amount is not None or note is not None:
            buyer['payments'].append({'row': r - 3, 'date': dt, 'amount': amount, 'status_or_note': note})
    buyer['paid_total'] = number(ws2['C16'].value)
    buyer['remaining'] = number(ws2['C17'].value)

    # خلاصه شیت اول؛ مقادیر فرمولی ممکن است تا ذخیره مجدد در Excel به‌روز نباشند.
    summary = {
        'project_name': 'پروژه ویلایی ارکیده',
        'area_sqm': number(ws1['K7'].value),
        'recorded_expense_total': number(ws1['K6'].value),
        'estimated_total': number(ws1['K15'].value),
        'remaining_budget': number(ws1['K16'].value),
        'sold_units': number(ws1['K10'].value),
        'remaining_participation_area': number(ws1['K9'].value),
        'sales_total': number(ws1['N13'].value),
        'current_checks': number(ws1['K24'].value),
        'passed_checks': number(ws1['K25'].value)
    }

    # ردیف‌های خلاصه در شیت ششم
    totals = {
        'actual': number(ws6['A65'].value),
        'initial_estimate': number(ws6['B65'].value),
        'updated_estimate': number(ws6['C65'].value),
        'area_sqm': number(ws6['C66'].value),
        'cost_per_sqm': number(ws6['C67'].value),
        'suggested_sale_per_sqm': number(ws6['C68'].value),
        'builder_remaining_area': number(ws6['C69'].value),
        'other_total': number(ws6['C70'].value)
    }
    # در صورت خالی بودن جمع‌های فرمولی، از جمع آیتم‌ها استفاده می‌شود.
    for key in ('actual', 'initial_estimate', 'updated_estimate'):
        if totals[key] is None:
            col = key
            totals[key] = sum_numbers(x[col] for x in budget)

    notes = []
    if not expenses:
        notes.append('در نسخه فعلی اکسل، ردیف هزینه‌ای با دسته‌بندی یا شرح ثبت‌شده پیدا نشد؛ بنابراین جمع هزینه‌های ثبت‌شده فعلاً صفر/ناموجود است.')
    if not buyer['payments'] and buyer['total_price'] in (None, 0):
        notes.append('اطلاعات قرارداد و پرداخت خریدار در شیت دوم هنوز تکمیل نشده است.')
    if summary['area_sqm'] is not None and totals['area_sqm'] is not None and summary['area_sqm'] != totals['area_sqm']:
        notes.append(f"مغایرت متراژ: شیت اول {summary['area_sqm']:,} مترمربع و شیت برآورد {totals['area_sqm']:,} مترمربع را نشان می‌دهد؛ پیش از تحلیل هزینه هر متر، مبنای متراژ را بررسی کنید.")
    notes.append('برای به‌روزرسانی مقادیر فرمولی، فایل را در Excel باز کنید، محاسبه کامل (Ctrl+Alt+F9) انجام دهید و ذخیره کنید؛ سپس extract_data.py را دوباره اجرا کنید.')

    data = {
        'project': 'پروژه ویلایی ارکیده',
        'source_file': source.name,
        'generated_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'summary': summary,
        'budget_totals': totals,
        'budget': budget,
        'expenses': expenses,
        'buyer': buyer,
        'data_quality': {
            'expense_rows_found': len(expenses),
            'budget_items_found': len(budget),
            'buyer_payment_rows_found': len(buyer['payments']),
            'notes': notes
        }
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'فایل ساخته شد: {output}')
    print(f'هزینه‌ها: {len(expenses)} | آیتم‌های برآورد: {len(budget)} | پرداخت‌های خریدار: {len(buyer["payments"])}')
    print(f'برآورد به‌روزشده: {totals["updated_estimate"]} | متراژ شیت اول: {summary["area_sqm"]} | متراژ شیت برآورد: {totals["area_sqm"]}')
    wb.close()

if __name__ == '__main__':
    main()
