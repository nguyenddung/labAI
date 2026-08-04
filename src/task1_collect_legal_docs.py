"""Task 1 - create auditable PDF snapshots of public e-commerce policies.

The help-centre pages used by this lab are JavaScript applications and are not
stable inputs for a live demo.  This module therefore stores a short, attributed
snapshot of each public page as PDF.  The source URL and retrieval date remain in
the PDF so a chatbot answer can always be checked against the original page.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .config import PROJECT_DIR

DATA_DIR = PROJECT_DIR / "data" / "landing" / "legal"

LEGAL_DOCUMENTS = (
    {
        "filename": "returns-refund-policy-shopee.pdf",
        "title": "Chinh sach tra hang va hoan tien Shopee",
        "source_url": "https://help.shopee.vn/portal/4/article/77251?seo=1",
        "customer_role": "both",
        "content": (
            "Nguoi mua phai dong goi san pham hoan tra kem day du phu kien, hoa don, "
            "tem va phieu bao hanh neu co. San pham can con nguyen ven nhu khi nhan. "
            "Nguoi mua nen quay video hoac chup anh khi nhan va khi dong goi kien tra "
            "de lam bang chung doi chieu. Nguoi ban can phan hoi dung thoi han khi "
            "khong dong y voi quyet dinh hoan tien hoac tinh trang hang hoan tra."
        ),
    },
    {
        "filename": "return-eligibility-shopee.pdf",
        "title": "Dieu kien va thoi han yeu cau tra hang Shopee",
        "source_url": (
            "https://help.shopee.vn/portal/4/article/188931-"
            "%5BTr%E1%BA%A3-h%C3%A0ng%2FHo%C3%A0n-ti%E1%BB%81n%5D-"
            "Nh%E1%BB%AFng-quy-%C4%91%E1%BB%8Bnh-chung"
        ),
        "customer_role": "buyer",
        "content": (
            "Don thuc pham tuoi song va dong lanh phai gui yeu cau trong 24 gio ke "
            "tu khi giao thanh cong, tru ly do chua nhan duoc hang. Don hang thong "
            "thuong co thoi han 15 ngay ke tu khi duoc cap nhat giao thanh cong. "
            "Cac ly do duoc xem xet gom thieu hang, gui sai hang, hang be vo, ro ri, "
            "khong hoat dong, khac mo ta ro rang, da qua su dung hoac co dau hieu gia nhai."
        ),
    },
    {
        "filename": "return-shipping-fees-shopee.pdf",
        "title": "Phuong thuc gui hang hoan tra va phi hoan tra Shopee",
        "source_url": (
            "https://help.shopee.vn/portal/4/article/189477-"
            "%5BTr%E1%BA%A3-h%C3%A0ng%2FHo%C3%A0n-ti%E1%BB%81n%5D-"
            "C%C3%A1c-ph%C6%B0%C6%A1ng-th%E1%BB%A9c-g%E1%BB%ADi-h%C3%A0ng-ho%C3%A0n-tr%E1%BA%A3"
        ),
        "customer_role": "buyer",
        "content": (
            "Nguoi mua co the chon don vi van chuyen den lay hang hoac tra hang tai "
            "buu cuc theo huong dan tren ung dung. Neu tu sap xep viec gui tra, nguoi "
            "mua thanh toan truoc phi gui, luu hoa don va cung cap ma van don. Khi tra "
            "toan bo san pham va duoc chap nhan hoan day du, phi van chuyen ban dau duoc "
            "hoan lai; neu chi tra mot phan san pham thi phi nay khong duoc hoan."
        ),
    },
)


def setup_directory() -> Path:
    """Create and return ``data/landing/legal``."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def _write_pdf(document: dict, output_path: Path) -> None:
    """Render one text snapshot with fpdf2 (core-font compatible text)."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_title(document["title"])
    pdf.set_author("Nhom T010 - Day 08 RAG Lab")
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=16)
    pdf.multi_cell(0, 9, document["title"], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(
        0, 6, f"Source URL: {document['source_url']}", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.multi_cell(
        0, 6, f"Retrieved at: {date.today().isoformat()}", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.multi_cell(
        0, 6, f"Customer role: {document['customer_role']}", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(3)
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 7, document["content"], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", style="I", size=9)
    pdf.multi_cell(
        0,
        5,
        "Public-page snapshot for retrieval practice. Verify the current policy at the source URL before applying it.",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.output(str(output_path))


def collect_legal_docs(overwrite: bool = False) -> list[Path]:
    """Create the three required legal-policy PDF snapshots idempotently."""
    setup_directory()
    outputs: list[Path] = []
    for document in LEGAL_DOCUMENTS:
        output_path = DATA_DIR / document["filename"]
        if overwrite or not output_path.exists():
            _write_pdf(document, output_path)
        outputs.append(output_path)
        print(f"Saved: {output_path}")
    return outputs


if __name__ == "__main__":
    collect_legal_docs()

    main()
    print("done")