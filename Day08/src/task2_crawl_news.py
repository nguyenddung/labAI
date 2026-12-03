"""Task 2 - collect an attributed Shopee customer-support knowledge base.

The public help centre is a JavaScript application, so live crawling is not
reliable enough to be the only source used in a classroom demo. Each configured
URL therefore has a concise, manually verified snapshot. Set
``RAG_ENABLE_CRAWLING=1`` to refresh it with Crawl4AI; noisy/empty output is
rejected and the verified snapshot remains available.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from .config import PROJECT_DIR, env_bool

DATA_DIR = PROJECT_DIR / "data" / "landing" / "news"
VERIFIED_AT = "2026-08-04"

SEED_ARTICLES = (
    {
        "doc_id": "shopee-return-refund-policy",
        "url": "https://help.shopee.vn/portal/4/article/77251?seo=1",
        "title": "Chính sách trả hàng và hoàn tiền Shopee",
        "topic": "returns_refunds",
        "customer_role": "both",
        "aliases": "trả hàng, hoàn tiền, return, refund, 15 ngày, 24 giờ",
        "anchor_terms": ("trả hàng", "hoàn tiền"),
        "content_markdown": """# Chính sách trả hàng và hoàn tiền Shopee

## Thời hạn và điều kiện

Người mua có thể gửi yêu cầu trả hàng/hoàn tiền trong 15 ngày kể từ khi đơn được cập nhật giao thành công. Riêng thực phẩm tươi sống hoặc đông lạnh, thời hạn là 24 giờ sau khi giao thành công. Một số trường hợp quá hạn có thể được Shopee xem xét riêng nhưng không phải quyền lợi mặc định.

Yêu cầu phải được tạo bằng chính tài khoản đã đặt đơn. Với đơn thanh toán COD hoặc chuyển khoản ngân hàng, tài khoản người mua phải liên kết một phương thức nhận hoàn tiền hợp lệ như tài khoản ngân hàng hoặc Ví ShopeePay trước khi gửi yêu cầu.

## Đóng gói và bằng chứng

Sản phẩm hoàn trả cần nguyên vẹn như lúc nhận, kèm phụ kiện, hóa đơn và tem hoặc phiếu bảo hành nếu có. Người mua phải quay video hoặc chụp ảnh khi nhận hàng và khi đóng gói kiện hoàn trả để Shopee sử dụng làm bằng chứng đối chiếu khi cần.

## Chi phí hoàn trả

Với hình thức lấy hàng tại nhà hoặc gửi tại bưu cục được hỗ trợ, người mua không phải trả phí hoàn hàng. Nếu tự sắp xếp vận chuyển, người mua thanh toán trước; cơ chế hoàn hoặc hỗ trợ chi phí phụ thuộc loại đơn và quyết định chấp thuận yêu cầu.
""",
    },
    {
        "doc_id": "shopee-submit-return-request",
        "url": "https://help.shopee.vn/portal/4/article/79233?seo=1",
        "title": "Hướng dẫn gửi yêu cầu trả hàng hoặc hoàn tiền",
        "topic": "returns_refunds",
        "customer_role": "buyer",
        "aliases": "khiếu nại, gửi yêu cầu, bằng chứng, video mở hộp, refund request",
        "anchor_terms": ("gửi yêu cầu", "bằng chứng"),
        "content_markdown": """# Hướng dẫn gửi yêu cầu trả hàng hoặc hoàn tiền

## Gửi từ trang đơn hàng

Trên ứng dụng Shopee, người mua vào **Tôi**, mở thẻ **Chờ giao hàng** hoặc **Đã giao**, chọn đơn cần xử lý rồi bấm **Trả hàng/Hoàn tiền**. Tiếp theo chọn tình huống, sản phẩm, lý do khiếu nại và phương án xử lý phù hợp. Biểu mẫu cần có mô tả tình trạng, email liên hệ và bằng chứng như ảnh sản phẩm hoặc video mở hộp trước khi bấm gửi.

## Gửi qua Trò Chuyện Với Shopee

Người mua cũng có thể vào **Tôi > Trò Chuyện Với Shopee > Khiếu nại trả hàng hoàn tiền**, chọn đơn, xác nhận đã nhận hay chưa nhận hàng, chọn lý do, tải ảnh/video rồi gửi yêu cầu.

## Thời gian xử lý

Yêu cầu thường được xử lý trong khoảng 3–5 ngày làm việc. Kết quả xuất hiện trong **Thông báo > Cập nhật đơn hàng** và/hoặc email. Nếu được chấp thuận, tiền hoàn có thể về trong 1–14 ngày làm việc tùy phương thức thanh toán. Trường hợp phải trả lại hàng, người mua chọn bưu tá đến lấy hoặc gửi tại bưu cục.
""",
    },
    {
        "doc_id": "shopee-return-shipping-fees",
        "url": "https://help.shopee.vn/portal/4/article/189477",
        "title": "Phương thức gửi hàng hoàn trả và phí hoàn trả",
        "topic": "returns_shipping",
        "customer_role": "buyer",
        "aliases": "gửi hàng hoàn trả, bưu cục, lấy hàng tại nhà, phí trả hàng",
        "anchor_terms": ("hoàn trả", "phí"),
        "content_markdown": """# Phương thức gửi hàng hoàn trả và phí hoàn trả

Người mua có thể chọn đơn vị vận chuyển đến lấy hàng hoặc mang kiện hàng đến bưu cục theo lựa chọn hiển thị trong ứng dụng. Hai hình thức do Shopee bố trí này được miễn phí hoàn hàng theo hướng dẫn của yêu cầu.

Nếu chọn **Tự sắp xếp**, người mua phải thanh toán trước phí gửi, giữ hóa đơn và cung cấp chính xác mã vận đơn, số điện thoại cùng địa chỉ nhận. Không gửi kiện hoàn theo hình thức thu hộ.

Khi toàn bộ sản phẩm trong đơn được trả và yêu cầu hoàn đầy đủ được chấp nhận, phí vận chuyển ban đầu được hoàn lại. Nếu chỉ trả một phần sản phẩm, phí vận chuyển ban đầu không được hoàn. Với đơn Shopee Mall tự sắp xếp, Shopee hoàn lại phí khi đáp ứng điều kiện; các đơn khác có thể nhận hỗ trợ theo chính sách áp dụng tại thời điểm xử lý.
""",
    },
    {
        "doc_id": "shopee-payment-methods",
        "url": "https://help.shopee.vn/portal/4/article/79198",
        "title": "Các phương thức thanh toán trên Shopee",
        "topic": "payments",
        "customer_role": "buyer",
        "aliases": "payment methods, ShopeePay, thẻ, QR, NAPAS, Apple Pay, Google Pay, COD, SPayLater",
        "anchor_terms": ("phương thức thanh toán", "ShopeePay"),
        "content_markdown": """# Các phương thức thanh toán trên Shopee

Shopee Việt Nam liệt kê các hình thức: Ví ShopeePay; thẻ tín dụng hoặc ghi nợ; trả góp bằng thẻ tín dụng; thanh toán QR; chuyển sang ứng dụng ngân hàng; thẻ nội địa NAPAS; Apple Pay; Google Pay; thanh toán khi nhận hàng (COD); và SPayLater. Tính khả dụng phụ thuộc thiết bị, ngân hàng, người bán, nhóm sản phẩm, giá trị đơn và điều kiện tài khoản.

Thẻ quốc tế được hỗ trợ có thể thuộc Visa, Mastercard, JCB hoặc American Express. Thanh toán QR dùng dịch vụ ngân hàng trực tuyến; thẻ NAPAS cần bật Internet Banking. Apple Pay và Google Pay chỉ hoạt động trên thiết bị tương thích và có giới hạn loại đơn. Không phải mọi shop đều bật COD.

SPayLater là hình thức mua trước trả sau do ngân hàng đối tác cung cấp, chỉ dành cho tài khoản đáp ứng điều kiện và trong hạn mức được cấp. Shopee không hỗ trợ giao dịch hoặc đặt cọc bên ngoài các phương thức chính thức hiển thị trên nền tảng.
""",
    },
    {
        "doc_id": "shopee-change-payment-method",
        "url": "https://help.shopee.vn/portal/4/article/79128-Huong-Dan-Doi-Phuong-Thuc-Thanh-Toan-Cho-Don-Hang-Tra-Truoc",
        "title": "Đổi phương thức thanh toán cho đơn hàng trả trước",
        "topic": "payments",
        "customer_role": "buyer",
        "aliases": "đổi thanh toán, change payment, chờ xác nhận, đơn trả trước",
        "anchor_terms": ("đổi phương thức thanh toán", "chờ xác nhận"),
        "content_markdown": """# Đổi phương thức thanh toán cho đơn hàng trả trước

Với đơn đủ điều kiện, người mua vào **Tôi > Chờ xác nhận**, chọn đơn hàng cần xử lý, bấm **Đổi phương thức thanh toán**, chọn phương thức mới rồi hoàn tất các bước thanh toán tiếp theo. Vì vậy không phải mọi trường hợp đều cần hủy đơn và đặt lại.

Tính năng này áp dụng cho đơn trả trước chưa thanh toán đủ và không thuộc nhóm Nạp thẻ & Dịch vụ. Các phương thức có thể đổi gồm thẻ tín dụng/ghi nợ, thẻ NAPAS, Ví ShopeePay, chuyển khoản ngân hàng, Apple Pay hoặc Google Pay tùy điều kiện hiển thị.

Nếu đơn đang hưởng ưu đãi riêng của phương thức cũ, người mua có thể không đổi được. Ưu đãi của phương thức mới cũng không tự động áp dụng sau khi thay đổi. Hãy dựa vào nút và thông báo thực tế trên trang đơn hàng.
""",
    },
    {
        "doc_id": "shopee-order-tracking",
        "url": "https://help.shopee.vn/portal/4/article/79491?seo=1",
        "title": "Tra cứu mã vận đơn và theo dõi đơn hàng",
        "topic": "order_tracking",
        "customer_role": "buyer",
        "aliases": "tracking, mã vận đơn, theo dõi đơn, vận chuyển, shipment",
        "anchor_terms": ("mã vận đơn", "theo dõi"),
        "content_markdown": """# Tra cứu mã vận đơn và theo dõi đơn hàng

Mã vận đơn là mã duy nhất dùng để theo dõi một đơn nội địa hoặc quốc tế và được in trên phiếu gửi hàng. Khi nhận kiện, người mua nên đối chiếu mã trên Shopee với mã trên kiện để bảo đảm đúng đơn đã đặt.

Để xem mã, vào **Tôi > Đơn mua**, chọn đơn cần kiểm tra, mở **Thông tin vận chuyển** rồi bấm **Xem**. Người mua có thể sao chép mã này, truy cập trang chính thức của đơn vị vận chuyển, nhập mã và chọn tra cứu.

Đối với đơn quốc tế, thông tin theo dõi có thể bao gồm chặng nước ngoài, thông quan và đơn vị giao chặng cuối tại Việt Nam. Thời gian dự kiến chỉ mang tính tham khảo và có thể thay đổi do vận hành, thời tiết hoặc thủ tục hải quan.
""",
    },
    {
        "doc_id": "shopee-place-order",
        "url": "https://help.shopee.vn/portal/4/article/79180",
        "title": "Cách mua và đặt hàng trên Shopee Việt Nam",
        "topic": "ordering",
        "customer_role": "buyer",
        "aliases": "mua hàng, đặt hàng, giỏ hàng, mua ngay, checkout, order",
        "anchor_terms": ("đặt hàng", "địa chỉ"),
        "content_markdown": """# Cách mua và đặt hàng trên Shopee Việt Nam

Shopee Việt Nam hỗ trợ đặt và giao hàng cho người mua có địa chỉ nhận hợp lệ tại Việt Nam. Người mua cần đăng nhập tài khoản hợp lệ, cập nhật số điện thoại hoặc địa chỉ cần thiết và kiểm tra thông tin sản phẩm, người bán, giá, đánh giá, nơi bán và bảo hành trước khi đặt.

Để mua ngay, mở trang sản phẩm, chọn **Mua ngay**, phân loại và số lượng; sau đó kiểm tra địa chỉ nhận, phương thức vận chuyển, phương thức thanh toán, Voucher hoặc Shopee Xu rồi bấm **Đặt hàng** và hoàn tất xác minh thanh toán.

Người mua cũng có thể chọn **Thêm vào Giỏ hàng**, mở giỏ, đánh dấu nhiều sản phẩm, điều chỉnh phân loại/số lượng rồi tiếp tục thanh toán. Phạm vi giao của Shopee Việt Nam khác với việc đăng ký và mua trực tiếp trên ứng dụng Shopee của một quốc gia khác.
""",
    },
    {
        "doc_id": "shopee-buy-from-another-country",
        "url": "https://help.shopee.vn/portal/4/article/79377",
        "title": "Mua hàng trên Shopee của quốc gia khác",
        "topic": "cross_border_buying",
        "customer_role": "buyer",
        "aliases": "quốc gia khác, nước ngoài, cross-border, overseas, Singapore, Malaysia, Indonesia",
        "anchor_terms": ("quốc gia khác", "địa chỉ nhận hàng"),
        "content_markdown": """# Mua hàng trên Shopee của quốc gia khác

Người dùng có thể mua trên các nền tảng Shopee của quốc gia khác, chẳng hạn Shopee Singapore, Malaysia hoặc Indonesia. Tuy nhiên, đơn mua trên nền tảng của quốc gia nào chỉ được giao tới địa chỉ nằm trong lãnh thổ quốc gia đó. Ví dụ, đơn đặt tại Shopee Singapore không được giao trực tiếp đến địa chỉ tại Việt Nam.

Để dùng Shopee của quốc gia khác qua ứng dụng, người dùng cần cài ứng dụng Shopee dành cho quốc gia đó và đăng ký tài khoản mới bằng số điện thoại đang hoạt động tại quốc gia tương ứng. Các yêu cầu tài khoản, thanh toán và giao nhận của thị trường đó vẫn được áp dụng.

Nếu đang ở Việt Nam và muốn nhận hàng tại Việt Nam, lựa chọn phù hợp hơn là tìm **Hàng Quốc tế** ngay trên Shopee Việt Nam. Đây là sản phẩm của người bán ngoài Việt Nam nhưng được niêm yết và hỗ trợ giao tới địa chỉ Việt Nam theo điều kiện của nền tảng trong nước.
""",
    },
    {
        "doc_id": "shopee-international-products",
        "url": "https://help.shopee.vn/portal/4/article/79091",
        "title": "Nhận biết Hàng Quốc tế trên Shopee Việt Nam",
        "topic": "international_orders",
        "customer_role": "buyer",
        "aliases": "Hàng Quốc tế, người bán nước ngoài, vận chuyển từ nước ngoài, imported goods",
        "anchor_terms": ("Hàng Quốc tế", "nước ngoài"),
        "content_markdown": """# Nhận biết Hàng Quốc tế trên Shopee Việt Nam

Hàng Quốc tế là sản phẩm do người bán ở ngoài lãnh thổ Việt Nam đăng bán trên Shopee Việt Nam. Trên trang thông tin sản phẩm, người mua có thể nhận biết qua dòng **Vận chuyển từ Nước ngoài**; tại trang tìm kiếm, sản phẩm có thể được gắn nhãn **Nước ngoài**.

Khái niệm này khác với việc mở ứng dụng Shopee Singapore hoặc một thị trường khác. Hàng Quốc tế được niêm yết trên nền tảng Việt Nam và có quy trình giao về địa chỉ Việt Nam, trong khi đơn đặt trực tiếp ở nền tảng nước ngoài chỉ giao trong lãnh thổ của nền tảng đó.

Trước khi đặt, người mua nên kiểm tra thời gian giao dự kiến, kênh vận chuyển, thông tin nhập khẩu cần cung cấp, chính sách trả hàng và phương thức thanh toán khả dụng cho chính sản phẩm đang xem.
""",
    },
    {
        "doc_id": "shopee-international-shipping",
        "url": "https://help.shopee.vn/portal/4/article/79651",
        "title": "Vận chuyển đơn hàng Quốc tế",
        "topic": "international_shipping",
        "customer_role": "buyer",
        "aliases": "Express International, Standard International, SPX, 7 đến 15 ngày, hải quan",
        "anchor_terms": ("đơn hàng Quốc tế", "7"),
        "content_markdown": """# Vận chuyển đơn hàng Quốc tế

Đơn Quốc tế trên Shopee có thể đi qua kênh **Express International** hoặc **Standard International**. Kênh áp dụng và ngày giao dự kiến được hiển thị tại trang thanh toán. Khi hàng đến Việt Nam, chặng giao cuối được Shopee cho biết là do SPX đảm nhận.

Thời gian giao thông thường khoảng 7–15 ngày. Đơn có thể đến muộn hơn do thời tiết, vận hành hoặc thủ tục thông quan của quốc gia liên quan. Người mua nên theo dõi các mốc vận chuyển trong ứng dụng thay vì chỉ dựa vào ngày dự kiến ban đầu.

Mã vận đơn dùng để tra cứu cả đơn nội địa và quốc tế. Nếu hành trình không cập nhật lâu, người mua cần kiểm tra thông báo trong ứng dụng và sử dụng kênh hỗ trợ chính thức, không cung cấp OTP hoặc thông tin thanh toán cho bên tự xưng là nhân viên vận chuyển.
""",
    },
    {
        "doc_id": "shopee-international-buyer-information",
        "url": "https://help.shopee.vn/portal/4/article/183296",
        "title": "Thông tin người mua cho đơn hàng Quốc tế",
        "topic": "international_customs",
        "customer_role": "buyer",
        "aliases": "CCCD, thông quan, nhập khẩu, buyer information, customs",
        "anchor_terms": ("thông tin", "nhập khẩu"),
        "content_markdown": """# Thông tin người mua cho đơn hàng Quốc tế

Đối với đơn Quốc tế thuộc phạm vi áp dụng, người mua phải bổ sung thông tin định danh theo yêu cầu nhập khẩu tại trang thanh toán. Trên ứng dụng phiên bản mới, chọn mục nhập thông tin CCCD dưới địa chỉ nhận hàng, điền đủ dữ liệu, xác nhận rồi tiếp tục đặt hàng. Nếu không cung cấp dữ liệu bắt buộc, đơn không thể hoàn tất.

Shopee cho biết thông tin này phục vụ tuân thủ quy định thông quan/nhập khẩu và chỉ cần nhập một lần, sau đó có thể chỉnh sửa khi cần. Theo bài hướng dẫn, Shopee không chuyển thông tin định danh cho người bán nước ngoài hoặc hãng vận chuyển; dữ liệu được xử lý theo Chính sách Bảo mật của nền tảng.

Người mua chỉ nên nhập thông tin trong ứng dụng hoặc trang chính thức. Không gửi ảnh giấy tờ, OTP, mật khẩu hay mã PIN qua tin nhắn bên ngoài cho người tự nhận là nhân viên hỗ trợ.
""",
    },
    {
        "doc_id": "shopee-seller-listing-policy",
        "url": "https://help.shopee.vn/portal/4/article/77246",
        "title": "Quy định đăng bán sản phẩm trên Shopee",
        "topic": "seller_listing",
        "customer_role": "seller",
        "aliases": "người bán, seller listing, sản phẩm cấm, hình ảnh, tên sản phẩm",
        "anchor_terms": ("đăng bán", "Người Bán"),
        "content_markdown": """# Quy định đăng bán sản phẩm trên Shopee

Quy định áp dụng cho mọi người bán trên Shopee. Người bán phải tuân thủ pháp luật liên quan, có giấy phép phù hợp khi thuộc trường hợp bắt buộc và bảo đảm chứng từ cung cấp là bản scan từ tài liệu gốc, không làm giả, sửa chữa hoặc tẩy xóa.

Nội dung phản động, khiêu dâm, bạo lực, xâm phạm bí mật, quyền sở hữu trí tuệ; động vật/chế phẩm bị cấm; sản phẩm thuộc danh sách cấm hoặc hạn chế; thông tin rác và nội dung gây hiểu nhầm không được đăng. Người bán cũng không được spam, đăng sai ngành hàng, tạo đơn ảo, gian lận đánh giá hoặc nâng giá bất hợp lý trước khuyến mãi.

Tiêu đề, hình ảnh, giá và mô tả phải thống nhất. Cần ít nhất một ảnh thật do người bán chụp, trong đó sản phẩm chiếm tối thiểu 40% diện tích ảnh. Tên sản phẩm phải rõ nghĩa bằng tiếng Việt có dấu, trùng khớp hình ảnh và không chứa từ khóa giả/nhái hay quảng cáo khuyến mãi không phù hợp.
""",
    },
    {
        "doc_id": "shopee-account-security",
        "url": "https://help.shopee.vn/portal/4/article/79290",
        "title": "Hướng dẫn bảo vệ tài khoản Shopee",
        "topic": "account_security",
        "customer_role": "both",
        "aliases": "bảo mật, lừa đảo, OTP, mật khẩu, PIN, phishing, security",
        "anchor_terms": ("bảo vệ tài khoản", "OTP"),
        "content_markdown": """# Hướng dẫn bảo vệ tài khoản Shopee

Không chia sẻ mật khẩu, mã OTP hoặc mã PIN Ví ShopeePay cho bất kỳ ai. Shopee cho biết nhân viên của họ không yêu cầu các thông tin này qua cuộc gọi, mạng xã hội, email hay Shopee Chat. Cần cảnh giác với thông báo trúng thưởng, đường link lạ và yêu cầu giao dịch bên ngoài nền tảng.

Nên đặt mật khẩu từ tám ký tự trở lên, phối hợp chữ, số và ký hiệu; không dùng số điện thoại, ngày sinh, chuỗi phổ biến hoặc cùng một mật khẩu cho nhiều tài khoản quan trọng. Mật khẩu đăng nhập Shopee và PIN ShopeePay nên khác nhau.

Chỉ đăng nhập và giao dịch trên ứng dụng hoặc website chính thức, thường xuyên cập nhật số điện thoại/email. Nếu thiết bị bị mất hoặc nghi ngờ tài khoản bị tấn công, người dùng cần liên hệ kênh chăm sóc khách hàng chính thức để khóa và bảo vệ tài khoản.
""",
    },
    {
        "doc_id": "shopee-privacy-policy",
        "url": "https://help.shopee.vn/portal/4/article/77244",
        "title": "Chính sách bảo mật Shopee",
        "topic": "privacy",
        "customer_role": "both",
        "aliases": "dữ liệu cá nhân, quyền riêng tư, privacy, xóa dữ liệu, bên thứ ba",
        "anchor_terms": ("dữ liệu cá nhân", "bảo mật"),
        "content_markdown": """# Chính sách bảo mật Shopee

Chính sách áp dụng cho cả người mua và người bán, mô tả cách Shopee thu thập, sử dụng, lưu giữ, tiết lộ và xử lý dữ liệu cá nhân. Dữ liệu có thể phát sinh khi đăng ký, sử dụng nền tảng, đặt hoặc nhận đơn, liên hệ hỗ trợ, gửi biểu mẫu, liên kết tài khoản hoặc cấp quyền trên thiết bị.

Shopee áp dụng các biện pháp bảo mật và giới hạn quyền truy cập hệ thống nhưng không cam kết an ninh tuyệt đối. Dữ liệu có thể được xử lý bởi công ty liên kết, nhà cung cấp dịch vụ vận chuyển, thanh toán, công nghệ, lưu trữ hoặc các bên được pháp luật cho phép, theo mục đích và quy định liên quan.

Người dùng có thể gửi yêu cầu về rút lại đồng ý, hạn chế/phản đối xử lý, truy cập, điều chỉnh hoặc cung cấp dữ liệu theo kênh của Chuyên viên Bảo vệ Dữ liệu Cá nhân. Việc rút đồng ý có thể khiến Shopee không tiếp tục cung cấp một số dịch vụ. Người bán nhận dữ liệu người mua chỉ được dùng cho giao dịch hợp lệ, phải bảo vệ và không tiết lộ trái phép.
""",
    },
)

ARTICLE_URLS = [article["url"] for article in SEED_ARTICLES]


def setup_directory() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def _clean_markdown(markdown: str) -> str:
    """Remove common help-centre chrome while preserving headings and lists."""
    markdown = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", markdown)
    markdown = re.sub(r"\[Image:[^\]]*\]", "", markdown, flags=re.IGNORECASE)
    stop_markers = ("Bạn có hài lòng với bài viết này?", "Google Tag Manager")
    for marker in stop_markers:
        position = markdown.find(marker)
        if position >= 0:
            markdown = markdown[:position]
    lines = [
        line.rstrip()
        for line in markdown.splitlines()
        if line.strip() not in {"Hài lòng", "Không hài lòng"}
    ]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _seed_for_url(url: str) -> dict:
    seed = next((item for item in SEED_ARTICLES if item["url"] == url), None)
    if seed is None:
        raise ValueError(f"URL is not configured: {url}")
    article = {key: value for key, value in seed.items() if key != "anchor_terms"}
    article.update(
        {
            "platform": "shopee_vietnam",
            "language": "vi",
            "verified_at": VERIFIED_AT,
            "date_crawled": datetime.now(timezone.utc).isoformat(),
            "source_domain": urlparse(url).netloc,
            "license_or_permission": "public_help_center_snapshot",
            "collection_mode": "verified_snapshot",
        }
    )
    return _with_quality_metadata(article)


def _with_quality_metadata(article: dict) -> dict:
    content = str(article.get("content_markdown", "")).strip()
    return {
        **article,
        "content_markdown": content,
        "word_count": len(content.split()),
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
    }


def _usable_crawl(markdown: str, seed: dict) -> bool:
    normalized = markdown.casefold()
    anchors = seed.get("anchor_terms", ())
    return len(markdown) >= 500 and all(term.casefold() in normalized for term in anchors)


async def crawl_article(url: str, use_network: bool | None = None) -> dict:
    """Return cleaned Crawl4AI content or its verified snapshot fallback."""
    if use_network is None:
        use_network = env_bool("RAG_ENABLE_CRAWLING", False)
    if not use_network:
        return _seed_for_url(url)

    seed_config = next(item for item in SEED_ARTICLES if item["url"] == url)
    try:
        from crawl4ai import AsyncWebCrawler

        async with AsyncWebCrawler() as crawler:
            result = await crawler.arun(url=url)
        raw_markdown = getattr(result, "markdown", "") or ""
        if hasattr(raw_markdown, "raw_markdown"):
            raw_markdown = raw_markdown.raw_markdown
        markdown = _clean_markdown(str(raw_markdown))
        if not _usable_crawl(markdown, seed_config):
            fallback = _seed_for_url(url)
            fallback["crawl_warning"] = "irrelevant_or_incomplete_content"
            return fallback
        article = _seed_for_url(url)
        metadata = getattr(result, "metadata", {}) or {}
        article.update(
            {
                "title": metadata.get("title") or article["title"],
                "content_markdown": markdown,
                "collection_mode": "crawl4ai",
            }
        )
        return _with_quality_metadata(article)
    except Exception as exc:
        fallback = _seed_for_url(url)
        fallback["crawl_warning"] = type(exc).__name__
        return fallback


async def crawl_all(use_network: bool | None = None) -> list[Path]:
    """Collect every source and save one deterministic JSON file per article."""
    setup_directory()
    outputs: list[Path] = []
    for index, url in enumerate(ARTICLE_URLS, 1):
        article = await crawl_article(url, use_network=use_network)
        output_path = DATA_DIR / f"article_{index:02d}.json"
        output_path.write_text(
            json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        outputs.append(output_path)
        print(
            f"Saved: {output_path.name} | {article['doc_id']} | "
            f"{article['word_count']} words | {article['collection_mode']}"
        )
    return outputs


if __name__ == "__main__":
    asyncio.run(crawl_all())
