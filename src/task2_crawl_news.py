"""
Task 2 — Crawl bài viết/hướng dẫn hỗ trợ khách hàng
về thương mại điện tử từ Shopee Việt Nam.
"""

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from crawl4ai import (
    AsyncWebCrawler,
    BrowserConfig,
    CacheMode,
    CrawlerRunConfig,
)


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "landing" / "news"

MIN_REQUIRED_ARTICLES = 5


# Dùng 6 bài để dự phòng một bài bị lỗi hoặc thay đổi nội dung.
ARTICLES = [
    {
        "url": "https://help.shopee.vn/portal/4/article/79198",
        "filename": "shopee_cac_phuong_thuc_thanh_toan.json",
        "expected_title": "Shopee hiện đang có những phương thức thanh toán nào?",
        "topic": "payment_methods",
        "customer_role": "buyer",
    },
    {
        "url": "https://help.shopee.vn/portal/4/article/79545",
        "filename": "shopee_thanh_toan_bang_the_tin_dung_ghi_no.json",
        "expected_title": "Cách thanh toán bằng thẻ tín dụng hoặc ghi nợ",
        "topic": "credit_debit_card_payment",
        "customer_role": "buyer",
    },
    {
        "url": "https://help.shopee.vn/portal/4/article/79456",
        "filename": "shopee_cau_hoi_thuong_gap_tra_gop.json",
        "expected_title": "Các câu hỏi thường gặp về trả góp",
        "topic": "installment_payment",
        "customer_role": "buyer",
    },
    {
        "url": "https://help.shopee.vn/portal/4/article/200848",
        "filename": "shopee_thanh_toan_ung_dung_ngan_hang.json",
        "expected_title": "Thanh toán bằng ứng dụng ngân hàng",
        "topic": "bank_application_payment",
        "customer_role": "buyer",
    },
    {
        "url": "https://help.shopee.vn/portal/4/article/79199",
        "filename": "shopee_thanh_toan_the_noi_dia_napas.json",
        "expected_title": "Hướng dẫn thanh toán bằng thẻ nội địa NAPAS",
        "topic": "napas_payment",
        "customer_role": "buyer",
    },
    {
        "url": "https://help.shopee.vn/portal/4/article/79295",
        "filename": "shopee_thanh_toan_khi_nhan_hang_cod.json",
        "expected_title": "Hướng dẫn thanh toán khi nhận hàng COD",
        "topic": "cash_on_delivery",
        "customer_role": "buyer",
    },
]


def setup_directory() -> None:
    """Tạo thư mục data/landing/news nếu chưa có."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"✓ Thư mục đã sẵn sàng: {DATA_DIR}")


def normalize_markdown(markdown: str) -> str:
    """Chuẩn hóa Markdown sau khi crawl."""

    markdown = markdown.replace("\u200b", "")
    markdown = markdown.replace("\xa0", " ")

    # Loại bỏ phần khảo sát cuối bài nếu Crawl4AI lấy kèm.
    markdown = re.sub(
        r"\n*Bạn có hài lòng với bài viết này\?.*$",
        "",
        markdown,
        flags=re.IGNORECASE | re.DOTALL,
    )

    # Thu gọn khoảng trắng thừa.
    markdown = re.sub(r"[ \t]+", " ", markdown)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)

    return markdown.strip()


def get_markdown_content(result: Any) -> str:
    """
    Lấy Markdown tương thích với nhiều phiên bản Crawl4AI.

    Ở phiên bản mới, result.markdown có thể là một
    MarkdownGenerationResult thay vì chuỗi thông thường.
    """

    markdown = getattr(result, "markdown", None)

    if markdown is None:
        return ""

    if isinstance(markdown, str):
        return normalize_markdown(markdown)

    raw_markdown = getattr(markdown, "raw_markdown", None)

    if isinstance(raw_markdown, str):
        return normalize_markdown(raw_markdown)

    fit_markdown = getattr(markdown, "fit_markdown", None)

    if isinstance(fit_markdown, str):
        return normalize_markdown(fit_markdown)

    if isinstance(markdown, dict):
        content = (
            markdown.get("raw_markdown")
            or markdown.get("fit_markdown")
            or markdown.get("markdown")
            or ""
        )

        return normalize_markdown(str(content))

    return normalize_markdown(str(markdown))


def extract_title(
    result: Any,
    content: str,
    fallback_title: str,
) -> str:
    """Lấy tiêu đề từ metadata hoặc heading đầu tiên."""

    metadata = getattr(result, "metadata", None) or {}

    if isinstance(metadata, dict):
        title = metadata.get("title")

        if isinstance(title, str) and title.strip():
            # Bỏ hậu tố tên website.
            title = re.sub(
                r"\s*\|\s*Shopee.*$",
                "",
                title,
                flags=re.IGNORECASE,
            )
            return title.strip()

    # Tìm heading Markdown đầu tiên.
    heading_match = re.search(
        r"^#{1,3}\s+(.+)$",
        content,
        flags=re.MULTILINE,
    )

    if heading_match:
        return heading_match.group(1).strip()

    return fallback_title


def validate_content(
    title: str,
    content: str,
    url: str,
) -> None:
    """
    Phát hiện trang SPA rỗng hoặc kết quả crawl không đủ nội dung.
    """

    plain_content = re.sub(r"[#*`\[\]()>\-_]", " ", content)
    plain_content = re.sub(r"\s+", " ", plain_content).strip()

    word_count = len(plain_content.split())

    if not title or title.lower() in {"unknown", "untitled"}:
        raise ValueError("Không lấy được tiêu đề bài viết.")

    if len(plain_content) < 400:
        raise ValueError(
            f"Nội dung quá ngắn ({len(plain_content)} ký tự). "
            "Trang có thể chỉ trả về tiêu đề hoặc SPA chưa render."
        )

    if word_count < 60:
        raise ValueError(
            f"Nội dung chỉ có {word_count} từ, không đủ để lưu."
        )

    normalized_title = re.sub(
        r"\s+",
        " ",
        title.lower(),
    ).strip()

    if plain_content.lower() == normalized_title:
        raise ValueError("Trang chỉ chứa tiêu đề, không có nội dung.")

    if "help.shopee.vn" not in url:
        raise ValueError("URL không thuộc nguồn chính thức help.shopee.vn.")


async def crawl_article(
    crawler: AsyncWebCrawler,
    article_config: dict[str, str],
    run_config: CrawlerRunConfig,
) -> dict[str, Any]:
    """
    Crawl một bài viết và trả về dữ liệu chuẩn hóa.
    """

    requested_url = article_config["url"]

    result = await crawler.arun(
        url=requested_url,
        config=run_config,
    )

    if not getattr(result, "success", False):
        error_message = getattr(
            result,
            "error_message",
            "Không rõ nguyên nhân",
        )
        raise RuntimeError(f"Crawl4AI thất bại: {error_message}")

    content = get_markdown_content(result)

    title = extract_title(
        result=result,
        content=content,
        fallback_title=article_config["expected_title"],
    )

    validate_content(
        title=title,
        content=content,
        url=requested_url,
    )

    final_url = getattr(result, "url", None) or requested_url
    crawled_at = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    return {
        "url": requested_url,
        "final_url": final_url,
        "title": title,
        "date_crawled": crawled_at,
        "content": content,
        "metadata": {
            "source_domain": "help.shopee.vn",
            "platform": "shopee_vietnam",
            "language": "vi",
            "topic": article_config["topic"],
            "customer_role": article_config["customer_role"],
            "content_format": "markdown",
            "character_count": len(content),
            "word_count": len(content.split()),
        },
    }


def save_article(
    article: dict[str, Any],
    filename: str,
) -> Path:
    """Lưu một bài viết thành một file JSON."""

    filepath = DATA_DIR / filename

    # Ghi qua file tạm để tránh tạo JSON hỏng nếu chương trình dừng giữa chừng.
    temporary_path = filepath.with_suffix(".json.tmp")

    temporary_path.write_text(
        json.dumps(
            article,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(filepath)

    return filepath


async def crawl_all() -> None:
    """Crawl toàn bộ danh sách bài viết."""

    setup_directory()

    browser_config = BrowserConfig(
        browser_type="chromium",
        headless=True,
        verbose=False,
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0 Safari/537.36"
        ),
    )

    # ssr-key-content là vùng chứa nội dung chính của bài Shopee.
    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        css_selector=".ssr-key-content",
        wait_for="css:.ssr-key-content",
        page_timeout=60_000,
        delay_before_return_html=1.5,
        word_count_threshold=10,
        remove_overlay_elements=True,
        excluded_tags=[
            "script",
            "style",
            "noscript",
            "iframe",
            "svg",
            "form",
            "button",
            "nav",
            "footer",
        ],
    )

    successful_articles = []
    failed_articles = []

    async with AsyncWebCrawler(config=browser_config) as crawler:
        for index, article_config in enumerate(ARTICLES, start=1):
            print(
                f"\n[{index}/{len(ARTICLES)}] "
                f"Crawling: {article_config['url']}"
            )

            try:
                article = await crawl_article(
                    crawler=crawler,
                    article_config=article_config,
                    run_config=run_config,
                )

                filepath = save_article(
                    article=article,
                    filename=article_config["filename"],
                )

                successful_articles.append(article)

                print(f"  ✓ Title: {article['title']}")
                print(
                    f"  ✓ Content: "
                    f"{article['metadata']['word_count']:,} từ"
                )
                print(f"  ✓ Saved: {filepath}")

            except Exception as error:
                failed_articles.append(
                    {
                        "url": article_config["url"],
                        "error": str(error),
                    }
                )
                print(f"  ✗ Bỏ qua bài viết: {error}")

            # Giãn request để tránh gửi liên tiếp quá nhanh.
            await asyncio.sleep(1)

    print("\n" + "=" * 65)
    print(
        f"Crawl thành công: "
        f"{len(successful_articles)}/{len(ARTICLES)}"
    )

    if failed_articles:
        print("\nCác bài crawl thất bại:")

        for failed in failed_articles:
            print(f"- {failed['url']}")
            print(f"  Lỗi: {failed['error']}")

    if len(successful_articles) < MIN_REQUIRED_ARTICLES:
        raise RuntimeError(
            "Task 2 chưa đạt: "
            f"cần ít nhất {MIN_REQUIRED_ARTICLES} bài hợp lệ, "
            f"nhưng chỉ crawl được {len(successful_articles)} bài."
        )

    print("\n✓ TASK 2 HOÀN THÀNH")
    print(
        f"✓ Đã lưu {len(successful_articles)} bài tại: {DATA_DIR}"
    )


if __name__ == "__main__":
    asyncio.run(crawl_all())