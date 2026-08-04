"""
Task 1 — Thu thập văn bản chính sách thương mại điện tử /
hỗ trợ khách hàng từ Shopee Việt Nam.
"""

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from fpdf import FPDF


# Nếu file Python nằm trong thư mục src/ hoặc tasks/,
# dữ liệu sẽ được lưu tại <project>/data/landing/legal/
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "landing" / "legal"


POLICIES = [
    {
        "title": "Chính sách trả hàng và hoàn tiền",
        "url": "https://help.shopee.vn/portal/4/article/77251",
        "filename": "shopee_chinh_sach_tra_hang_hoan_tien.pdf",
        "customer_role": "both",
        "document_type": "return_refund_policy",
    },
    {
        "title": "Các phương thức thanh toán trên Shopee",
        "url": "https://help.shopee.vn/portal/4/article/79198",
        "filename": "shopee_phuong_thuc_thanh_toan.pdf",
        "customer_role": "buyer",
        "document_type": "payment_methods",
    },
    {
        "title": "Chính sách bảo mật",
        "url": "https://help.shopee.vn/portal/4/article/77244",
        "filename": "shopee_chinh_sach_bao_mat.pdf",
        "customer_role": "both",
        "document_type": "privacy_policy",
    },
]


class PolicyPDF(FPDF):
    """PDF có header và footer đơn giản."""

    def header(self):
        if self.page_no() > 1:
            self.set_font("DejaVu", size=8)
            self.set_text_color(110, 110, 110)
            self.cell(
                0,
                6,
                "Tài liệu chính sách Shopee Việt Nam",
                align="R",
            )
            self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font("DejaVu", size=8)
        self.set_text_color(120, 120, 120)
        self.cell(
            0,
            10,
            f"Trang {self.page_no()}/{{nb}}",
            align="C",
        )


def setup_directory() -> None:
    """Tạo thư mục data/landing/legal nếu chưa có."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"✓ Thư mục đã sẵn sàng: {DATA_DIR}")


def create_http_session() -> requests.Session:
    """Tạo HTTP session với header giống trình duyệt."""

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0 Safari/537.36"
            ),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,*/*;q=0.8"
            ),
            "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.7",
        }
    )
    return session


def normalize_text(text: str) -> str:
    """Chuẩn hóa khoảng trắng nhưng giữ xuống dòng."""

    text = unicodedata.normalize("NFC", text)
    text = text.replace("\xa0", " ")
    text = text.replace("\u200b", "")

    lines = []

    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()

        if line:
            lines.append(line)

    return "\n".join(lines)


def download_html(
    session: requests.Session,
    url: str,
) -> str:
    """Tải HTML và kiểm tra response."""

    response = session.get(url, timeout=30)
    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "").lower()

    if "text/html" not in content_type:
        raise ValueError(
            f"URL không trả về HTML. Content-Type: {content_type}"
        )

    if len(response.text) < 1_000:
        raise ValueError(
            "Nội dung HTML quá ngắn, có thể trang chưa render đầy đủ."
        )

    return response.text


def extract_article(html: str) -> tuple[str, str]:
    """
    Trích xuất tiêu đề và nội dung bài viết Shopee.

    Ưu tiên vùng ssr-key-content vì đây là nội dung đã được
    Shopee render phía server.
    """

    soup = BeautifulSoup(html, "html.parser")

    title_element = soup.select_one("#hcArticleTitle")

    if title_element is None:
        title_element = soup.find(["h1", "h2"])

    if title_element is None:
        raise ValueError("Không tìm thấy tiêu đề bài viết.")

    title = normalize_text(title_element.get_text(" ", strip=True))

    selectors = [
        ".ssr-key-content",
        "[class*='pcContent']",
        "[class*='article-content']",
        "article",
    ]

    content_element = None

    for selector in selectors:
        candidate = soup.select_one(selector)

        if candidate is not None:
            candidate_text = candidate.get_text(" ", strip=True)

            if len(candidate_text) >= 500:
                content_element = candidate
                break

    if content_element is None:
        raise ValueError(
            "Không tìm thấy nội dung thật của bài viết. "
            "Trang có thể đang dùng JavaScript để render."
        )

    # Loại bỏ các thành phần không phải nội dung chính.
    for unwanted in content_element.select(
        "script, style, noscript, iframe, svg, button, form"
    ):
        unwanted.decompose()

    # Chèn ký hiệu cho danh sách để PDF dễ đọc hơn.
    for li in content_element.find_all("li"):
        current_text = li.get_text(" ", strip=True)

        if current_text and not re.match(r"^(\d+[.)]|[-•])", current_text):
            li.insert(0, "• ")

    # Thêm xuống dòng cho các block HTML.
    block_tags = [
        "p",
        "div",
        "section",
        "h1",
        "h2",
        "h3",
        "h4",
        "li",
        "table",
        "tr",
    ]

    for tag_name in block_tags:
        for tag in content_element.find_all(tag_name):
            tag.append("\n")

    content = normalize_text(
        content_element.get_text(separator="\n", strip=True)
    )

    # Chặn trường hợp crawl được mỗi tiêu đề hoặc nội dung quá ít.
    if len(content) < 500:
        raise ValueError(
            f"Nội dung chỉ có {len(content)} ký tự. "
            "Có thể trang SPA chưa trả về nội dung thật."
        )

    if content.lower() == title.lower():
        raise ValueError("Trang chỉ chứa tiêu đề, không có nội dung chính sách.")

    return title, content


def find_unicode_font() -> tuple[Path, Path]:
    """Tìm font Unicode hỗ trợ tiếng Việt trên Windows/Linux/macOS."""

    regular_fonts = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]

    bold_fonts = [
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/calibrib.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]

    regular = next(
        (font for font in regular_fonts if font.exists()),
        None,
    )
    bold = next(
        (font for font in bold_fonts if font.exists()),
        regular,
    )

    if regular is None:
        raise FileNotFoundError(
            "Không tìm thấy font Unicode. "
            "Hãy kiểm tra font Arial hoặc DejaVu Sans trên máy."
        )

    return regular, bold


def clean_text_for_pdf(text: str) -> str:
    """
    Loại các ký tự điều khiển và emoji có thể không được font PDF hỗ trợ.
    """

    cleaned_characters = []

    for char in text:
        code = ord(char)
        category = unicodedata.category(char)

        if char in "\n\t":
            cleaned_characters.append(char)
        elif category.startswith("C"):
            continue
        elif code > 0xFFFF:
            # Loại emoji và ký tự ngoài Basic Multilingual Plane.
            continue
        else:
            cleaned_characters.append(char)

    return "".join(cleaned_characters)


def create_pdf(
    title: str,
    content: str,
    source_url: str,
    output_path: Path,
    customer_role: str,
) -> None:
    """Chuyển nội dung chính sách thành PDF Unicode."""

    regular_font, bold_font = find_unicode_font()

    pdf = PolicyPDF(format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)

    pdf.add_font(
        "DejaVu",
        style="",
        fname=str(regular_font),
        uni=True,
    )

    pdf.add_font(
        "DejaVu",
        style="B",
        fname=str(bold_font),
        uni=True,
    )

    pdf.set_title("Shopee Vietnam Policy")
    pdf.set_author("Shopee Vietnam")
    pdf.set_subject(
        f"Official Shopee policy; customer_role={customer_role}"
    )
    pdf.set_keywords(
        f"Shopee, legal, policy, customer_role:{customer_role}"
    )
    pdf.set_creator("Task 1 - Ecommerce policy collector")

    pdf.add_page()

    pdf.set_font("DejaVu", style="B", size=16)
    pdf.set_text_color(238, 77, 45)
    pdf.multi_cell(
        0,
        9,
        clean_text_for_pdf(title),
        align="C",
    )

    pdf.ln(4)

    collected_at = datetime.now(timezone.utc).astimezone()

    pdf.set_font("DejaVu", size=9)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(
        0,
        5,
        clean_text_for_pdf(
            f"Nguồn chính thức: {source_url}\n"
            f"Customer role: {customer_role}\n"
            f"Thu thập lúc: {collected_at.isoformat(timespec='seconds')}"
        ),
    )

    pdf.ln(5)
    pdf.set_draw_color(220, 220, 220)
    pdf.line(
        pdf.l_margin,
        pdf.get_y(),
        pdf.w - pdf.r_margin,
        pdf.get_y(),
    )
    pdf.ln(5)

    pdf.set_font("DejaVu", size=10.5)
    pdf.set_text_color(25, 25, 25)

    for paragraph in content.split("\n"):
        paragraph = clean_text_for_pdf(paragraph.strip())

        if not paragraph:
            continue

        # Nhận diện tiêu đề/mục đánh số để in đậm.
        is_heading = bool(
            re.match(
                r"^(\d+(\.\d+)*[.)]?\s+|[IVX]+[.)]\s+)",
                paragraph,
            )
        )

        if is_heading and len(paragraph) < 180:
            pdf.set_font("DejaVu", style="B", size=10.5)
        else:
            pdf.set_font("DejaVu", size=10.5)

        pdf.multi_cell(
            0,
            6,
            paragraph,
            align="J",
        )
        pdf.ln(1.5)

    pdf.output(str(output_path))


def build_metadata(
    policy: dict[str, str],
    extracted_title: str,
    content: str,
) -> dict[str, Any]:
    """Tạo metadata cho một tài liệu."""

    return {
        "file_name": policy["filename"],
        "title": extracted_title,
        "source_url": policy["url"],
        "source_domain": "help.shopee.vn",
        "platform": "shopee_vietnam",
        "document_type": policy["document_type"],
        "customer_role": policy["customer_role"],
        "language": "vi",
        "content_format": "pdf",
        "source_format": "html",
        "character_count": len(content),
        "collected_at": datetime.now(timezone.utc).isoformat(),
    }


def save_metadata(
    pdf_path: Path,
    metadata: dict[str, Any],
) -> None:
    """
    Lưu metadata sidecar cạnh PDF.

    Ví dụ:
    shopee_chinh_sach_bao_mat.pdf
    shopee_chinh_sach_bao_mat.metadata.json
    """

    metadata_path = pdf_path.with_suffix(".metadata.json")

    metadata_path.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def save_manifest(all_metadata: list[dict[str, Any]]) -> None:
    """Lưu manifest tổng hợp để pipeline ingestion sử dụng."""

    manifest_json = DATA_DIR / "documents_metadata.json"
    manifest_json.write_text(
        json.dumps(
            all_metadata,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    manifest_jsonl = DATA_DIR / "documents_metadata.jsonl"

    jsonl_content = "\n".join(
        json.dumps(item, ensure_ascii=False)
        for item in all_metadata
    )

    manifest_jsonl.write_text(
        jsonl_content + "\n",
        encoding="utf-8",
    )


def collect_policy(
    session: requests.Session,
    policy: dict[str, str],
) -> dict[str, Any]:
    """Thu thập, kiểm tra và tạo PDF cho một chính sách."""

    print(f"\n→ Đang thu thập: {policy['title']}")
    print(f"  URL: {policy['url']}")

    html = download_html(session, policy["url"])
    extracted_title, content = extract_article(html)

    print(
        f"  ✓ Trích xuất thành công: "
        f"{len(content):,} ký tự"
    )

    output_path = DATA_DIR / policy["filename"]

    create_pdf(
        title=extracted_title,
        content=content,
        source_url=policy["url"],
        output_path=output_path,
        customer_role=policy["customer_role"],
    )

    metadata = build_metadata(
        policy=policy,
        extracted_title=extracted_title,
        content=content,
    )

    save_metadata(output_path, metadata)

    print(f"  ✓ Đã tạo PDF: {output_path.name}")
    print(f"  ✓ customer_role: {policy['customer_role']}")

    return metadata


def main() -> None:
    setup_directory()
    session = create_http_session()

    all_metadata = []
    errors = []

    for policy in POLICIES:
        try:
            metadata = collect_policy(session, policy)
            all_metadata.append(metadata)
        except Exception as error:
            errors.append(
                {
                    "title": policy["title"],
                    "url": policy["url"],
                    "error": str(error),
                }
            )
            print(f"  ✗ Không thể thu thập: {error}")

    if all_metadata:
        save_manifest(all_metadata)
        print("\n✓ Đã tạo documents_metadata.json")
        print("✓ Đã tạo documents_metadata.jsonl")

    print("\n" + "=" * 60)
    print(f"Thu thập thành công: {len(all_metadata)}/{len(POLICIES)}")

    if errors:
        print("\nCác tài liệu bị lỗi:")

        for error in errors:
            print(f"- {error['title']}: {error['error']}")

    if len(all_metadata) < 3:
        raise RuntimeError(
            "Task chưa đạt yêu cầu: cần ít nhất 3 tài liệu hợp lệ."
        )

    print(f"\n✓ TASK 1 HOÀN THÀNH")
    print(f"✓ Dữ liệu được lưu tại: {DATA_DIR}")


if __name__ == "__main__":
    main()