from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image as RLImage,
)
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from reportlab.platypus import (
    Table as RLTable,
)


def generate_all_fixtures(output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()

    # 1. text_page.pdf
    text_pdf_path = output_dir / "text_page.pdf"
    doc1 = SimpleDocTemplate(str(text_pdf_path), pagesize=letter)
    story1 = []

    h1_style = ParagraphStyle(
        "H1",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontSize=14,
        leading=18,
        spaceAfter=8,
    )
    body_style = styles["Normal"]

    story1.append(Paragraph("SECTION I: RISK FACTORS", h1_style))
    story1.append(Paragraph("Internal Risks", h2_style))
    story1.append(
        Paragraph(
            "Our company faces significant exposure to raw material price volatility, "
            "particularly polysilicon wafers and solar glass.",
            body_style,
        )
    )
    story1.append(Spacer(1, 10))
    story1.append(
        Paragraph("1. We depend on top 5 customers for more than 40% of revenue.", body_style)
    )
    story1.append(
        Paragraph(
            "2. Foreign exchange fluctuations may adversely impact profit after tax.",
            body_style,
        )
    )
    doc1.build(story1)

    # 2. shareholding_table.pdf (35 data rows + 1 header row)
    table_pdf_path = output_dir / "shareholding_table.pdf"
    doc2 = SimpleDocTemplate(str(table_pdf_path), pagesize=letter)
    story2 = []

    story2.append(Paragraph("CAPITAL STRUCTURE AND SHAREHOLDING PATTERN", h1_style))
    story2.append(Paragraph("Statement of Shareholding Pattern", h2_style))

    table_data = [["Category", "Name of Shareholder", "No. of Shares", "Percentage (%)"]]
    for i in range(1, 36):
        category = "Promoter" if i <= 5 else ("Institutional" if i <= 20 else "Public")
        table_data.append(
            [
                category,
                f"Shareholder Entity {i}",
                f"{1000000 - i * 15000:,}",
                f"{max(0.1, 15.0 - i * 0.35):.2f}%",
            ]
        )

    rl_table = RLTable(table_data, repeatRows=1)
    rl_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C5E8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story2.append(rl_table)
    doc2.build(story2)

    # 3. scanned_page.pdf (Image-only bitmap without native text layer)
    scanned_pdf_path = output_dir / "scanned_page.pdf"
    img_path = output_dir / "scanned_raw.png"
    img = Image.new("RGB", (600, 400), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), "CERTIFICATE OF INCORPORATION", fill=(20, 20, 20))
    draw.text((40, 80), "Corporate Identity Number: U29299MH1990PLC059468", fill=(40, 40, 40))
    draw.text((40, 120), "Company Name: WAAREE ENERGIES LIMITED", fill=(40, 40, 40))
    draw.text((40, 160), "Registered under the Companies Act, 1956.", fill=(50, 50, 50))
    img.save(img_path)

    doc3 = SimpleDocTemplate(str(scanned_pdf_path), pagesize=letter)
    story3 = [RLImage(str(img_path), width=500, height=333)]
    doc3.build(story3)

    # 4. corrupt.pdf
    corrupt_pdf_path = output_dir / "corrupt.pdf"
    corrupt_pdf_path.write_bytes(b"%PDF-1.4\n<corrupt stream truncated header without trailer>")

    return {
        "text": text_pdf_path,
        "table": table_pdf_path,
        "scanned": scanned_pdf_path,
        "corrupt": corrupt_pdf_path,
    }


if __name__ == "__main__":
    fixtures = generate_all_fixtures(Path(__file__).parent)
    print("Generated fixtures:", {k: str(v) for k, v in fixtures.items()})
