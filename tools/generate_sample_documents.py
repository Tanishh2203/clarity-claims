"""
Build mock medical documents that match the
Plum Claims test cases.

Documents produced (in ./sample_documents/):
  - Prescription_TC004_Rajesh.pdf       (TC004 (viral fever consultation)
  - HospitalBill_TC004_Rajesh.pdf       (TC004 (₹1,500 total)
  - HospitalBill_BLURRY.png             (blurred copy for TC002-style demos
  - DentalBill_TC006_Priya.pdf          (TC006 (root canal + whitening)
  - Prescription_TC010_Deepak.pdf       (TC010 (Apollo consultation)
  - HospitalBill_TC010_Apollo.pdf       (TC010 (₹4,500 at Apollo)
  - PharmacyBill_extra.pdf              (extra example)
  - LabReport_extra.pdf                 (extra example)

All names, IDs, GSTINs, and amounts are FAKE. Patient names come from the
policy_terms.json roster so the documents match real test-case members.

Run:  python3 generate_sample_documents.py
"""

from __future__ import annotations
import os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from PIL import Image, ImageFilter, ImageDraw

OUT_DIR = "sample_documents"
os.makedirs(OUT_DIR, exist_ok=True)


# ============================================================
# Drawing helpers
# ============================================================

def _box(c: canvas.Canvas, x: float, y: float, w: float, h: float):
    """Draw a thin border box."""
    c.setLineWidth(0.6)
    c.rect(x, y, w, h, stroke=1, fill=0)


def _hr(c: canvas.Canvas, x1: float, x2: float, y: float):
    c.setLineWidth(0.4)
    c.line(x1, y, x2, y)


def _header_block(c, x, y, w, lines, font="Helvetica", size=10, gap=14):
    """Draw a stack of header lines. Returns y-position after."""
    cur_y = y
    for i, ln in enumerate(lines):
        if i == 0:
            c.setFont("Helvetica-Bold", size + 1)
        else:
            c.setFont(font, size - 1)
        c.drawString(x, cur_y, ln)
        cur_y -= gap
    return cur_y


def _kv_row(c, x, y, label, value, label_w=130, font="Helvetica", size=10):
    c.setFont(font, size)
    c.drawString(x, y, label)
    c.setFont("Helvetica-Bold", size)
    c.drawString(x + label_w, y, value)


# ============================================================
# 1. Prescription for TC004 (Rajesh Kumar, viral fever)
# ============================================================

def prescription_rajesh_tc004(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm                        # margin
    box_w = W - 2 * M
    top = H - M

    # Outer border
    _box(c, M, M, box_w, H - 2 * M)

    # ----- Doctor header -----
    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "Dr. Arun Sharma, MBBS, MD (Internal Medicine)",
        "Reg. No: KA/45678/2015",
        "City Medical Centre, 12 MG Road, Bengaluru – 560001",
        "Ph: +91-80-25551234",
    ])
    _hr(c, M, M + box_w, y - 4)

    # ----- Patient block -----
    y -= 22
    _kv_row(c, M + 12, y, "Patient:", "Rajesh Kumar")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "01-Nov-2024", label_w=40)
    y -= 16
    _kv_row(c, M + 12, y, "Age / Gender:", "39 yrs / Male")
    y -= 16
    _kv_row(c, M + 12, y, "Chief Complaint:", "Fever × 3 days, body ache, mild headache")
    _hr(c, M, M + box_w, y - 8)

    # ----- Diagnosis -----
    y -= 24
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Diagnosis:")
    c.setFont("Helvetica", 11)
    c.drawString(M + 90, y, "Viral Fever")

    # ----- Rx -----
    y -= 22
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Rx:")
    c.setFont("Helvetica", 10)
    y -= 16
    rx_lines = [
        "1.  Tab. Paracetamol 650 mg   —   1-1-1   ×  5 days   (after food)",
        "2.  Tab. Vitamin C 500 mg     —   0-0-1   ×  7 days",
        "3.  Cap. Limcee                —   1 daily ×  5 days",
        "4.  Adequate fluids, rest. Tepid sponging for fever > 101°F.",
    ]
    for ln in rx_lines:
        c.drawString(M + 24, y, ln)
        y -= 14

    # ----- Investigations -----
    y -= 6
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Investigations advised:")
    c.setFont("Helvetica", 10)
    y -= 14
    c.drawString(M + 24, y, "CBC, Dengue NS1 Antigen")

    # ----- Follow up -----
    y -= 20
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Follow-up:")
    c.setFont("Helvetica", 10)
    c.drawString(M + 90, y, "After 5 days if no improvement.")

    # ----- Signature -----
    y -= 60
    c.setFont("Helvetica-Oblique", 10)
    c.drawRightString(M + box_w - 12, y, "Dr. Arun Sharma")
    c.setFont("Helvetica", 9)
    c.drawRightString(M + box_w - 12, y - 12, "[Signature & Stamp]")

    c.save()


# ============================================================
# 2. Hospital bill for TC004 (Rajesh Kumar, ₹1,500)
# ============================================================

def hospital_bill_rajesh_tc004(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "CITY MEDICAL CENTRE",
        "12 MG Road, Bengaluru – 560001",
        "GSTIN: 29ABCDE1234X1ZX     Ph: 080-25551234",
    ])
    _hr(c, M, M + box_w, y - 4)

    # Bill header
    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(W / 2, y, "BILL / RECEIPT")
    y -= 22
    _kv_row(c, M + 12, y, "Bill No:", "CMC/2024/08321")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "01-Nov-2024", label_w=40)
    _hr(c, M, M + box_w, y - 8)

    # Patient details
    y -= 22
    _kv_row(c, M + 12, y, "Patient Name:", "Rajesh Kumar")
    y -= 16
    _kv_row(c, M + 12, y, "Age / Gender:", "39 / Male")
    y -= 16
    _kv_row(c, M + 12, y, "Referring Doctor:", "Dr. Arun Sharma")
    _hr(c, M, M + box_w, y - 8)

    # Line items header
    y -= 22
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "DESCRIPTION")
    c.drawRightString(M + box_w - 200, y, "QTY")
    c.drawRightString(M + box_w - 110, y, "RATE")
    c.drawRightString(M + box_w - 12, y, "AMOUNT")
    _hr(c, M + 12, M + box_w - 12, y - 4)

    # Line items
    line_items = [
        ("Consultation Fee (OPD)",        1, 1000.00, 1000.00),
        ("CBC (Complete Blood Count)",    1,  200.00,  200.00),
        ("Dengue NS1 Antigen Test",       1,  300.00,  300.00),
    ]
    c.setFont("Helvetica", 10)
    y -= 18
    for desc, qty, rate, amt in line_items:
        c.drawString(M + 12, y, desc)
        c.drawRightString(M + box_w - 200, y, str(qty))
        c.drawRightString(M + box_w - 110, y, f"{rate:,.2f}")
        c.drawRightString(M + box_w - 12, y, f"{amt:,.2f}")
        y -= 16
    _hr(c, M + 12, M + box_w - 12, y - 2)

    # Totals
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(M + box_w - 220, y, "Subtotal:")
    c.drawRightString(M + box_w - 12, y, "1,500.00")
    y -= 16
    c.drawString(M + box_w - 220, y, "GST (0% on medical services):")
    c.drawRightString(M + box_w - 12, y, "0.00")
    y -= 16
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + box_w - 220, y, "TOTAL AMOUNT:")
    c.drawRightString(M + box_w - 12, y, "Rs. 1,500.00")

    # Payment
    y -= 36
    c.setFont("Helvetica", 9)
    c.drawString(M + 12, y, "Payment Mode: Cash / UPI / Card")
    y -= 14
    c.drawString(M + 12, y, "Received in good condition.")

    y -= 36
    c.drawRightString(M + box_w - 12, y, "[Cashier Stamp & Signature]")

    c.save()


# ============================================================
# 3. Dental bill for TC006 (Priya Singh)
# ============================================================

def dental_bill_priya_tc006(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "SMILE PLUS DENTAL CLINIC",
        "Dr. Neha Kapoor, BDS, MDS (Conservative Dentistry)",
        "Reg. No: KA/61234/2017",
        "204 Indiranagar 100 Ft Road, Bengaluru – 560038",
        "GSTIN: 29SMPDC2233P1Z9   Ph: 080-49001234",
    ])
    _hr(c, M, M + box_w, y - 4)

    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(W / 2, y, "DENTAL TREATMENT BILL")
    y -= 22
    _kv_row(c, M + 12, y, "Bill No:", "SPD/2024/01457")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "15-Oct-2024", label_w=40)
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    _kv_row(c, M + 12, y, "Patient Name:", "Priya Singh")
    y -= 16
    _kv_row(c, M + 12, y, "Age / Gender:", "32 / Female")
    y -= 16
    _kv_row(c, M + 12, y, "Treating Dentist:", "Dr. Neha Kapoor")
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "PROCEDURE / DESCRIPTION")
    c.drawRightString(M + box_w - 12, y, "AMOUNT")
    _hr(c, M + 12, M + box_w - 12, y - 4)

    items = [
        ("Root Canal Treatment (Tooth 36) — incl. medicaments & temporary filling", 8000.00),
        ("Teeth Whitening (cosmetic procedure, in-office)",                          4000.00),
    ]
    c.setFont("Helvetica", 10)
    y -= 20
    for desc, amt in items:
        c.drawString(M + 12, y, desc)
        c.drawRightString(M + box_w - 12, y, f"{amt:,.2f}")
        y -= 18

    _hr(c, M + 12, M + box_w - 12, y - 2)
    y -= 18
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + box_w - 220, y, "TOTAL AMOUNT:")
    c.drawRightString(M + box_w - 12, y, "Rs. 12,000.00")

    y -= 40
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(M + 12, y, "Note: Teeth whitening is a cosmetic procedure and may not be covered by insurance.")

    y -= 50
    c.drawRightString(M + box_w - 12, y, "Dr. Neha Kapoor, BDS, MDS")
    c.drawRightString(M + box_w - 12, y - 12, "[Clinic Stamp & Signature]")

    c.save()


# ============================================================
# 4. Prescription for TC010 (Deepak Shah, Apollo)
# ============================================================

def prescription_deepak_tc010(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "Dr. Meera Iyer, MBBS, DNB (General Medicine)",
        "Reg. No: KA/52341/2014",
        "APOLLO HOSPITALS, 154/11 Bannerghatta Road, Bengaluru",
        "Ph: +91-80-26304050",
    ])
    _hr(c, M, M + box_w, y - 4)

    y -= 22
    _kv_row(c, M + 12, y, "Patient:", "Deepak Shah")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "03-Nov-2024", label_w=40)
    y -= 16
    _kv_row(c, M + 12, y, "Age / Gender:", "41 yrs / Male")
    y -= 16
    _kv_row(c, M + 12, y, "Chief Complaint:", "Sore throat, low-grade fever × 2 days, body ache")
    _hr(c, M, M + box_w, y - 8)

    y -= 24
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Diagnosis:")
    c.setFont("Helvetica", 11)
    c.drawString(M + 90, y, "Upper Respiratory Tract Infection (URI)")

    y -= 22
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Rx:")
    c.setFont("Helvetica", 10)
    y -= 16
    rx_lines = [
        "1.  Tab. Azithromycin 500 mg   —   1-0-0   ×  3 days",
        "2.  Tab. Paracetamol 500 mg    —   SOS for fever, max 4/day",
        "3.  Cough syrup (Ascoril LS)   —   2 tsp × thrice daily ×  5 days",
        "4.  Steam inhalation twice daily, warm saline gargles.",
    ]
    for ln in rx_lines:
        c.drawString(M + 24, y, ln)
        y -= 14

    y -= 8
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + 12, y, "Follow-up:")
    c.setFont("Helvetica", 10)
    c.drawString(M + 90, y, "After 1 week if symptoms persist.")

    y -= 60
    c.setFont("Helvetica-Oblique", 10)
    c.drawRightString(M + box_w - 12, y, "Dr. Meera Iyer")
    c.setFont("Helvetica", 9)
    c.drawRightString(M + box_w - 12, y - 12, "[Apollo Hospitals Stamp]")

    c.save()


# ============================================================
# 5. Apollo hospital bill for TC010 (₹4,500)
# ============================================================

def hospital_bill_apollo_tc010(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "APOLLO HOSPITALS",
        "154/11 Bannerghatta Road, Bengaluru – 560076",
        "GSTIN: 29APOLL4567L1ZA     Ph: 080-26304050",
    ])
    _hr(c, M, M + box_w, y - 4)

    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(W / 2, y, "OUT-PATIENT BILL / RECEIPT")
    y -= 22
    _kv_row(c, M + 12, y, "Bill No:", "APL/OPD/2024/47812")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "03-Nov-2024", label_w=40)
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    _kv_row(c, M + 12, y, "Patient Name:", "Deepak Shah")
    y -= 16
    _kv_row(c, M + 12, y, "Age / Gender:", "41 / Male")
    y -= 16
    _kv_row(c, M + 12, y, "Consulting Doctor:", "Dr. Meera Iyer")
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "DESCRIPTION")
    c.drawRightString(M + box_w - 200, y, "QTY")
    c.drawRightString(M + box_w - 110, y, "RATE")
    c.drawRightString(M + box_w - 12, y, "AMOUNT")
    _hr(c, M + 12, M + box_w - 12, y - 4)

    line_items = [
        ("Consultation – General Medicine (Senior)",  1, 1500.00, 1500.00),
        ("Throat swab culture",                       1,  800.00,  800.00),
        ("Nebulisation (in OPD)",                     1,  500.00,  500.00),
        ("Pharmacy (in-house dispensary)",            1, 1700.00, 1700.00),
    ]
    c.setFont("Helvetica", 10)
    y -= 18
    for desc, qty, rate, amt in line_items:
        c.drawString(M + 12, y, desc)
        c.drawRightString(M + box_w - 200, y, str(qty))
        c.drawRightString(M + box_w - 110, y, f"{rate:,.2f}")
        c.drawRightString(M + box_w - 12, y, f"{amt:,.2f}")
        y -= 16
    _hr(c, M + 12, M + box_w - 12, y - 2)

    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(M + box_w - 220, y, "Subtotal:")
    c.drawRightString(M + box_w - 12, y, "4,500.00")
    y -= 16
    c.drawString(M + box_w - 220, y, "GST (0% on medical services):")
    c.drawRightString(M + box_w - 12, y, "0.00")
    y -= 16
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + box_w - 220, y, "TOTAL AMOUNT:")
    c.drawRightString(M + box_w - 12, y, "Rs. 4,500.00")

    y -= 36
    c.setFont("Helvetica", 9)
    c.drawString(M + 12, y, "Payment Mode: Card / UPI")
    y -= 50
    c.drawRightString(M + box_w - 12, y, "[Apollo Cashier Stamp]")

    c.save()


# ============================================================
# 6. Extra: pharmacy bill
# ============================================================

def pharmacy_bill_extra(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "HEALTH FIRST PHARMACY",
        "Drug Lic. No: KA-BLR-20-12345",
        "22 Brigade Road, Bengaluru – 560025",
        "GSTIN: 29HFPHARM89K1Z7    Ph: 080-25556789",
    ])
    _hr(c, M, M + box_w, y - 4)

    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(W / 2, y, "RETAIL INVOICE")
    y -= 22
    _kv_row(c, M + 12, y, "Bill No:", "HFP-24-09821")
    _kv_row(c, M + box_w / 2 + 10, y, "Date:", "01-Nov-2024", label_w=40)
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    _kv_row(c, M + 12, y, "Patient:", "Rajesh Kumar")
    y -= 16
    _kv_row(c, M + 12, y, "Prescribed by:", "Dr. Arun Sharma")
    _hr(c, M, M + box_w, y - 8)

    y -= 22
    c.setFont("Helvetica-Bold", 9)
    c.drawString(M + 12, y, "MEDICINE")
    c.drawRightString(M + box_w - 240, y, "BATCH")
    c.drawRightString(M + box_w - 170, y, "EXP")
    c.drawRightString(M + box_w - 120, y, "QTY")
    c.drawRightString(M + box_w - 70, y, "MRP")
    c.drawRightString(M + box_w - 12, y, "AMT")
    _hr(c, M + 12, M + box_w - 12, y - 4)

    items = [
        ("Paracetamol 650 mg (tablet)",   "A2341", "03/26", 15, 2.50,  37.50),
        ("Vitamin C 500 mg (tablet)",     "B7821", "06/26", 10, 4.00,  40.00),
        ("Limcee chewable",               "L1023", "08/26",  5, 6.00,  30.00),
    ]
    c.setFont("Helvetica", 9)
    y -= 18
    for desc, batch, exp, qty, mrp, amt in items:
        c.drawString(M + 12, y, desc)
        c.drawRightString(M + box_w - 240, y, batch)
        c.drawRightString(M + box_w - 170, y, exp)
        c.drawRightString(M + box_w - 120, y, str(qty))
        c.drawRightString(M + box_w - 70, y, f"{mrp:.2f}")
        c.drawRightString(M + box_w - 12, y, f"{amt:,.2f}")
        y -= 16
    _hr(c, M + 12, M + box_w - 12, y - 2)

    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(M + box_w - 220, y, "Subtotal:")
    c.drawRightString(M + box_w - 12, y, "107.50")
    y -= 16
    c.drawString(M + box_w - 220, y, "Discount (5%):")
    c.drawRightString(M + box_w - 12, y, "-5.38")
    y -= 16
    c.setFont("Helvetica-Bold", 11)
    c.drawString(M + box_w - 220, y, "NET AMOUNT:")
    c.drawRightString(M + box_w - 12, y, "Rs. 102.12")

    y -= 50
    c.setFont("Helvetica", 9)
    c.drawString(M + 12, y, "Pharmacist: R. Sharma")
    c.drawRightString(M + box_w - 12, y, "[Pharmacy Stamp]")

    c.save()


# ============================================================
# 7. Extra: lab report
# ============================================================

def lab_report_extra(path: str):
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    M = 18 * mm
    box_w = W - 2 * M
    top = H - M
    _box(c, M, M, box_w, H - 2 * M)

    y = top - 18
    y = _header_block(c, M + 12, y, box_w - 24, [
        "PRECISION DIAGNOSTICS PVT LTD",
        "NABL Accredited Lab  |  Lab ID: KA-NABL-1234",
        "45 Jayanagar 4th Block, Bengaluru – 560011",
        "Ph: 080-26701234",
    ])
    _hr(c, M, M + box_w, y - 4)

    y -= 22
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(W / 2, y, "LABORATORY REPORT")

    y -= 22
    _kv_row(c, M + 12, y, "Patient:", "Rajesh Kumar")
    _kv_row(c, M + box_w / 2 + 10, y, "Sample ID:", "PD-2024-18723", label_w=70)
    y -= 16
    _kv_row(c, M + 12, y, "Age / Sex:", "39 / Male")
    _kv_row(c, M + box_w / 2 + 10, y, "Sample Date:", "01-Nov-2024", label_w=80)
    y -= 16
    _kv_row(c, M + 12, y, "Ref. Doctor:", "Dr. Arun Sharma")
    _kv_row(c, M + box_w / 2 + 10, y, "Report Date:", "01-Nov-2024", label_w=80)
    _hr(c, M, M + box_w, y - 8)

    # Test results header
    y -= 22
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "TEST")
    c.drawString(M + 220, y, "RESULT")
    c.drawString(M + 300, y, "UNIT")
    c.drawString(M + 370, y, "NORMAL RANGE")
    _hr(c, M + 12, M + box_w - 12, y - 4)

    # Section: CBC
    y -= 18
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "Complete Blood Count (CBC):")

    rows = [
        ("Hemoglobin",      "13.2",       "g/dL",   "13.0 – 17.0"),
        ("WBC Count",       "9,800",      "/uL",    "4,500 – 11,000"),
        ("Platelet Count",  "185,000",    "/uL",    "150,000 – 450,000"),
        ("RBC Count",       "4.85",       "M/uL",   "4.5 – 5.9"),
    ]
    c.setFont("Helvetica", 10)
    y -= 16
    for name, result, unit, ref in rows:
        c.drawString(M + 24, y, name)
        c.drawString(M + 220, y, result)
        c.drawString(M + 300, y, unit)
        c.drawString(M + 370, y, ref)
        y -= 14

    # Dengue
    y -= 10
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "Dengue Panel:")
    c.setFont("Helvetica", 10)
    y -= 16
    c.drawString(M + 24, y, "Dengue NS1 Antigen")
    c.drawString(M + 220, y, "NEGATIVE")
    c.drawString(M + 370, y, "—")

    # Remarks
    y -= 28
    c.setFont("Helvetica-Bold", 10)
    c.drawString(M + 12, y, "Remarks:")
    c.setFont("Helvetica", 10)
    y -= 14
    c.drawString(M + 24, y, "WBC count is within normal limits. Dengue NS1 negative.")
    y -= 14
    c.drawString(M + 24, y, "Clinical correlation advised.")

    # Pathologist
    y -= 50
    c.drawRightString(M + box_w - 12, y, "Dr. Meena Pillai, MD (Pathology)")
    c.drawRightString(M + box_w - 12, y - 12, "Reg. No: KA/89012/2018")
    c.drawRightString(M + box_w - 12, y - 24, "[Signature & Lab Stamp]")

    c.save()


# ============================================================
# 8. Render hospital bill as PNG, then blur it for TC002-style demos
# ============================================================

def make_blurry_bill_png(source_pdf: str, png_path: str):
    """
    Render the hospital bill PDF to a PNG, then apply Gaussian blur so the
    text is illegible, for testing the UNREADABLE document path.

    Uses pdf2image if available; falls back to drawing a degraded image directly.
    """
    try:
        from pdf2image import convert_from_path
        images = convert_from_path(source_pdf, dpi=120, first_page=1, last_page=1)
        img = images[0]
    except Exception:
        # Fallback: build a "fake scan" image from scratch
        img = Image.new("RGB", (1240, 1754), color="white")
        draw = ImageDraw.Draw(img)
        # Draw a few rough black strokes resembling text rows
        for i, y in enumerate(range(120, 1500, 90)):
            draw.rectangle([(80, y), (1160, y + 28)], fill=(200, 200, 200))

    # Apply heavy blur to simulate an unreadable phone photo
    blurred = img.filter(ImageFilter.GaussianBlur(radius=6))
    # Add a slight tint to make it look like a bad scan
    blurred = blurred.convert("RGB")
    # Save
    blurred.save(png_path, "PNG", optimize=True)


# ============================================================
# Run all
# ============================================================

def main():
    print(f"Generating sample documents into ./{OUT_DIR}/ ...")

    targets = [
        ("Prescription_TC004_Rajesh.pdf",  prescription_rajesh_tc004,
         "TC004: clean prescription, viral fever, Rajesh Kumar (EMP001)"),
        ("HospitalBill_TC004_Rajesh.pdf",  hospital_bill_rajesh_tc004,
         "TC004: hospital bill totalling Rs. 1,500"),
        ("DentalBill_TC006_Priya.pdf",     dental_bill_priya_tc006,
         "TC006: dental bill: Root Canal Rs. 8,000 + Teeth Whitening Rs. 4,000"),
        ("Prescription_TC010_Deepak.pdf",  prescription_deepak_tc010,
         "TC010: prescription at Apollo, Deepak Shah (EMP010)"),
        ("HospitalBill_TC010_Apollo.pdf",  hospital_bill_apollo_tc010,
         "TC010: Apollo Hospitals bill totalling Rs. 4,500"),
        ("PharmacyBill_extra.pdf",         pharmacy_bill_extra,
         "Extra: pharmacy bill"),
        ("LabReport_extra.pdf",            lab_report_extra,
         "Extra: diagnostic lab report"),
    ]
    for fname, fn, desc in targets:
        path = os.path.join(OUT_DIR, fname)
        fn(path)
        print(f"  ✓  {fname}    — {desc}")

    # Blurry version for TC002
    src = os.path.join(OUT_DIR, "HospitalBill_TC004_Rajesh.pdf")
    blurry_path = os.path.join(OUT_DIR, "HospitalBill_BLURRY.png")
    make_blurry_bill_png(src, blurry_path)
    print(f"  ✓  HospitalBill_BLURRY.png    — TC002-style unreadable document (blurred)")

    print("\nDone. Files are in:", os.path.abspath(OUT_DIR))


if __name__ == "__main__":
    main()
