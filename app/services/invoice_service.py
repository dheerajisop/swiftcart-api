from typing import Optional

from app.models.order import Order


def _format_address(snapshot: Optional[dict]) -> str:
    if not snapshot:
        return "N/A"
    parts = [
        snapshot.get("street"),
        ", ".join(p for p in (snapshot.get("city"), snapshot.get("state"), snapshot.get("postal_code")) if p),
        snapshot.get("country"),
    ]
    return " | ".join(p for p in parts if p)


def generate_invoice_pdf(order: Order) -> bytes:
    """Render a one-page PDF invoice without image-processing dependencies."""
    lines = [
        ("INVOICE", 20),
        (f"Order #{order.order_number}", 12),
        (f"Order date: {order.order_date.strftime('%Y-%m-%d')}", 11),
        (f"Payment status: {order.payment_status}", 11),
        ("", 8),
        ("Billing Address", 12),
        (_format_address(order.billing_address_snapshot), 10),
        ("", 8),
        ("Shipping Address", 12),
        (_format_address(order.shipping_address_snapshot), 10),
        ("", 8),
        ("Items", 12),
        ("Product                         Qty  Unit Price  Line Total", 10),
    ]

    for item in order.order_items:
        unit_price = float(item.unit_price)
        lines.append(
            (
                f"{item.product.name[:30]:<30} {item.quantity:>3}  "
                f"${unit_price:>9.2f}  ${unit_price * item.quantity:>9.2f}",
                10,
            )
        )

    lines.extend(
        [
            ("", 8),
            (f"Subtotal                       ${float(order.subtotal):.2f}", 11),
            (f"Discount                      -${float(order.discount_amount):.2f}", 11),
            (f"Tax                            ${float(order.tax_amount):.2f}", 11),
            (f"Shipping                       ${float(order.shipping_amount):.2f}", 11),
            (f"Total                          ${float(order.total_amount):.2f}", 12),
        ]
    )

    def pdf_text(text: str) -> str:
        encoded = text.encode("cp1252", errors="replace").decode("cp1252")
        return encoded.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = []
    y = 720
    for text, size in lines:
        if text:
            content.extend(
                [
                    "BT",
                    f"/F1 {size} Tf",
                    f"72 {y} Td",
                    f"({pdf_text(text)}) Tj",
                    "ET",
                ]
            )
        y -= 18 if size <= 12 else 22

    stream = "\n".join(content).encode("cp1252", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)
