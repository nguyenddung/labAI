"""
Task 3 — Convert toàn bộ file trong data/landing/ thành Markdown.

Định dạng hỗ trợ:
- PDF
- DOCX/DOC
- JSON

Output được lưu trong data/standardized/ và giữ nguyên cấu trúc thư mục.
"""

import json
from pathlib import Path
from typing import Any

from markitdown import MarkItDown


PROJECT_DIR = Path(__file__).resolve().parent.parent
LANDING_DIR = PROJECT_DIR / "data" / "landing"
OUTPUT_DIR = PROJECT_DIR / "data" / "standardized"

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".json",
}


def setup_directories() -> None:
    """Kiểm tra input và tạo thư mục output."""

    if not LANDING_DIR.exists():
        raise FileNotFoundError(
            f"Không tìm thấy thư mục landing: {LANDING_DIR}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"✓ Landing directory: {LANDING_DIR}")
    print(f"✓ Output directory:  {OUTPUT_DIR}")


def get_markitdown_text(result: Any) -> str:
    """
    Lấy nội dung từ kết quả MarkItDown.

    Hỗ trợ cả result.text_content và result.markdown
    để tương thích với nhiều phiên bản.
    """

    text_content = getattr(result, "text_content", None)

    if isinstance(text_content, str):
        return text_content.strip()

    markdown = getattr(result, "markdown", None)

    if isinstance(markdown, str):
        return markdown.strip()

    if markdown is not None:
        return str(markdown).strip()

    return ""


def convert_with_markitdown(
    converter: MarkItDown,
    filepath: Path,
) -> str:
    """Convert file local bằng MarkItDown."""

    # convert_local an toàn hơn vì chỉ cho phép đọc file local.
    if hasattr(converter, "convert_local"):
        result = converter.convert_local(str(filepath))
    else:
        # Tương thích với phiên bản MarkItDown cũ.
        result = converter.convert(str(filepath))

    content = get_markitdown_text(result)

    if not content:
        raise ValueError(
            "MarkItDown không trích xuất được nội dung."
        )

    return content


def markdown_metadata_value(value: Any) -> str:
    """Chuẩn hóa giá trị metadata để đưa vào Markdown."""

    if value is None or value == "":
        return "N/A"

    value = str(value)
    value = value.replace("\r", " ")
    value = value.replace("\n", " ")

    return value.strip()


def convert_news_json(filepath: Path) -> str:
    """
    Chuyển JSON bài viết Task 2 thành Markdown.

    Hỗ trợ cả:
    - content
    - content_markdown
    """

    data = json.loads(
        filepath.read_text(encoding="utf-8")
    )

    if not isinstance(data, dict):
        raise ValueError(
            "JSON bài viết phải là một object."
        )

    title = markdown_metadata_value(
        data.get("title", "Unknown")
    )
    source_url = markdown_metadata_value(
        data.get("url", "N/A")
    )
    final_url = markdown_metadata_value(
        data.get("final_url", source_url)
    )
    date_crawled = markdown_metadata_value(
        data.get("date_crawled", "N/A")
    )

    metadata = data.get("metadata", {})

    if not isinstance(metadata, dict):
        metadata = {}

    platform = markdown_metadata_value(
        metadata.get("platform", "shopee_vietnam")
    )
    language = markdown_metadata_value(
        metadata.get("language", "vi")
    )
    topic = markdown_metadata_value(
        metadata.get("topic", "customer_support")
    )
    customer_role = markdown_metadata_value(
        metadata.get("customer_role", "buyer")
    )

    # Task 2 mới dùng content; code mẫu cũ dùng content_markdown.
    content = (
        data.get("content")
        or data.get("content_markdown")
        or ""
    )

    if not isinstance(content, str):
        content = str(content)

    content = content.strip()

    if len(content) < 100:
        raise ValueError(
            f"Nội dung bài viết quá ngắn: {len(content)} ký tự."
        )

    header = (
        f"# {title}\n\n"
        f"**Source:** {source_url}\n\n"
        f"**Final URL:** {final_url}\n\n"
        f"**Crawled:** {date_crawled}\n\n"
        f"**Platform:** {platform}\n\n"
        f"**Language:** {language}\n\n"
        f"**Topic:** {topic}\n\n"
        f"**Customer role:** {customer_role}\n\n"
        "---\n\n"
    )

    return header + content


def is_news_article_json(filepath: Path) -> bool:
    """
    Kiểm tra JSON có phải bài viết Task 2 hay không.

    Không coi các file metadata của Task 1 là bài viết news.
    """

    try:
        relative_path = filepath.relative_to(LANDING_DIR)
    except ValueError:
        return False

    if "news" not in relative_path.parts:
        return False

    try:
        data = json.loads(
            filepath.read_text(encoding="utf-8")
        )
    except (json.JSONDecodeError, UnicodeDecodeError):
        return False

    if not isinstance(data, dict):
        return False

    return bool(
        data.get("content")
        or data.get("content_markdown")
    )


def build_output_path(filepath: Path) -> Path:
    """
    Tạo đường dẫn output và giữ nguyên cấu trúc thư mục.

    Ví dụ:
    data/landing/legal/a.pdf
        -> data/standardized/legal/a.md

    data/landing/news/b.json
        -> data/standardized/news/b.md
    """

    relative_path = filepath.relative_to(LANDING_DIR)
    output_path = OUTPUT_DIR / relative_path.with_suffix(".md")

    return output_path


def save_markdown(
    output_path: Path,
    content: str,
) -> None:
    """Lưu Markdown an toàn qua file tạm."""

    content = content.strip()

    if not content:
        raise ValueError("Không thể lưu Markdown rỗng.")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_suffix(".md.tmp")

    temporary_path.write_text(
        content + "\n",
        encoding="utf-8",
    )

    temporary_path.replace(output_path)


def find_input_files() -> list[Path]:
    """Scan toàn bộ file được hỗ trợ trong data/landing."""

    files = [
        filepath
        for filepath in LANDING_DIR.rglob("*")
        if (
            filepath.is_file()
            and filepath.suffix.lower()
            in SUPPORTED_EXTENSIONS
        )
    ]

    return sorted(
        files,
        key=lambda path: str(path).lower(),
    )


def convert_file(
    converter: MarkItDown,
    filepath: Path,
) -> Path:
    """Convert một file sang Markdown."""

    output_path = build_output_path(filepath)

    if (
        filepath.suffix.lower() == ".json"
        and is_news_article_json(filepath)
    ):
        content = convert_news_json(filepath)
        conversion_method = "JSON article extractor"
    else:
        content = convert_with_markitdown(
            converter=converter,
            filepath=filepath,
        )
        conversion_method = "MarkItDown"

    save_markdown(
        output_path=output_path,
        content=content,
    )

    print(f"  ✓ Method: {conversion_method}")
    print(f"  ✓ Saved:  {output_path}")

    return output_path


def convert_all() -> None:
    """Convert toàn bộ file trong landing sang Markdown."""

    print("=" * 65)
    print("Task 3: Convert Landing Data to Markdown")
    print("=" * 65)

    setup_directories()

    input_files = find_input_files()

    if not input_files:
        raise RuntimeError(
            f"Không tìm thấy file PDF, DOCX, DOC hoặc JSON "
            f"trong {LANDING_DIR}"
        )

    print(f"\nTìm thấy {len(input_files)} file cần convert.")

    converter = MarkItDown(
        enable_plugins=False,
    )

    successful_files = []
    failed_files = []
    used_output_paths: set[Path] = set()

    for index, filepath in enumerate(
        input_files,
        start=1,
    ):
        relative_path = filepath.relative_to(LANDING_DIR)
        output_path = build_output_path(filepath)

        print(
            f"\n[{index}/{len(input_files)}] "
            f"Converting: {relative_path}"
        )

        # Phát hiện trường hợp cùng tên nhưng khác extension,
        # ví dụ document.pdf và document.docx.
        if output_path in used_output_paths:
            error = (
                "Trùng đường dẫn output với một file khác: "
                f"{output_path}"
            )

            failed_files.append(
                {
                    "file": filepath,
                    "error": error,
                }
            )

            print(f"  ✗ {error}")
            continue

        try:
            saved_path = convert_file(
                converter=converter,
                filepath=filepath,
            )

            used_output_paths.add(saved_path)
            successful_files.append(saved_path)

        except Exception as error:
            failed_files.append(
                {
                    "file": filepath,
                    "error": str(error),
                }
            )

            print(f"  ✗ Convert thất bại: {error}")

    print("\n" + "=" * 65)
    print(f"Tổng file đầu vào: {len(input_files)}")
    print(f"Thành công:          {len(successful_files)}")
    print(f"Thất bại:            {len(failed_files)}")

    if failed_files:
        print("\nDanh sách file thất bại:")

        for failed in failed_files:
            relative_path = failed["file"].relative_to(
                LANDING_DIR
            )

            print(f"- {relative_path}")
            print(f"  Lỗi: {failed['error']}")

        raise RuntimeError(
            f"Task 3 chưa hoàn thành: "
            f"còn {len(failed_files)} file convert thất bại."
        )

    print("\n✓ TASK 3 HOÀN THÀNH")
    print(f"✓ Output tại: {OUTPUT_DIR}")


if __name__ == "__main__":
    convert_all()