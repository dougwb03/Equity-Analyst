"""Create a polished, direct-PDF speaker script for the Team Ledger presentation."""
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, KeepTogether)


OUT = "presentation/Team_Ledger_Presentation_Script.pdf"
NAVY = colors.HexColor("#102A43")
TEAL = colors.HexColor("#007C83")
MINT = colors.HexColor("#EAF4F4")
SLATE = colors.HexColor("#52616B")
LINE = colors.HexColor("#C7D2D9")


def page_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(TEAL)
    canvas.setLineWidth(2)
    canvas.line(0.72 * inch, 0.55 * inch, 7.78 * inch, 0.55 * inch)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SLATE)
    canvas.drawString(0.72 * inch, 0.35 * inch, "Team Ledger | FIN 67110")
    canvas.drawRightString(7.78 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def p(text, style):
    return Paragraph(text, style)


def stage(story, timing, owner, slides, purpose, lines, styles):
    header = Table([[p(timing, styles["time"]), p(f"<b>{owner}</b> | {slides}", styles["stagehead"]) ]], colWidths=[1.25 * inch, 5.8 * inch])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL),
        ("BACKGROUND", (1, 0), (1, 0), MINT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    body = [header, Spacer(1, 5), p(f"<b>{purpose}</b>", styles["purpose"])]
    body += [p(f"&bull; {line}", styles["bullet"]) for line in lines]
    story.append(KeepTogether(body))
    story.append(Spacer(1, 8))


def main():
    doc = SimpleDocTemplate(OUT, pagesize=letter, rightMargin=0.72*inch,
                            leftMargin=0.72*inch, topMargin=0.62*inch,
                            bottomMargin=0.76*inch)
    sample = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle("title", parent=sample["Title"], fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=colors.black, spaceAfter=5),
        "subtitle": ParagraphStyle("subtitle", parent=sample["BodyText"], fontName="Helvetica", fontSize=10.5, leading=14, textColor=SLATE, spaceAfter=14),
        "h1": ParagraphStyle("h1", parent=sample["Heading1"], fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=NAVY, spaceBefore=9, spaceAfter=5),
        "body": ParagraphStyle("body", parent=sample["BodyText"], fontName="Helvetica", fontSize=10.3, leading=13.4, textColor=colors.black, spaceAfter=5),
        "time": ParagraphStyle("time", parent=sample["BodyText"], alignment=TA_LEFT, fontName="Helvetica-Bold", fontSize=9.2, leading=11, textColor=colors.white),
        "stagehead": ParagraphStyle("stagehead", parent=sample["BodyText"], fontName="Helvetica", fontSize=9.2, leading=11, textColor=NAVY),
        "purpose": ParagraphStyle("purpose", parent=sample["BodyText"], fontName="Helvetica-Bold", fontSize=10, leading=12.5, textColor=NAVY, spaceAfter=3),
        "bullet": ParagraphStyle("bullet", parent=sample["BodyText"], fontName="Helvetica", fontSize=9.7, leading=12.3, textColor=colors.black, leftIndent=11, firstLineIndent=-8, spaceAfter=2),
        "small": ParagraphStyle("small", parent=sample["BodyText"], fontName="Helvetica", fontSize=7.6, leading=9.5, textColor=SLATE),
    }
    story = [p("Team Ledger Presentation Script", styles["title"]),
             p("FIN 67110 Equity Research Desk | Ten-minute presentation with prepared Lululemon case and live demonstration", styles["subtitle"]),
             p("Run order", styles["h1"]),
             p("Start the instructor-selected ticker in the browser UI before Slide 1. Leave the run active in the background. Present the desk and the prepared Lululemon example while it works. Return to the live result after Slide 11.", styles["body"]),
             p("Timing and speaking notes", styles["h1"])]

    stage(story, "0:00-0:30", "Douglas", "Before Slide 1", "Start the live run", [
        "Open LSEG Workspace Desktop before class and confirm that it is signed in.",
        "When the instructor gives the ticker, Exhibit 99.1 URL, and EDGAR Accepted time, enter the ticker in the browser UI and select Run desk.",
        "Say: We will let the unfamiliar ticker run in the background. First, we will show the evidence controls that produce the same output structure."
    ], styles)
    stage(story, "0:30-1:10", "Douglas", "Slides 1-2", "Client question", [
        "Say: Team Ledger serves an absolute-return investor. The question is whether saved filing evidence supports a view that the company appears worth more or less than its filing-time price.",
        "Say: We separate the business explanation from the final action. The worksheet owns Buy, Hold, or Sell."
    ], styles)
    stage(story, "1:10-2:05", "Douglas", "Slides 3-4", "Workflow and hand-off", [
        "Say: CP1 built the filing reader and roles. CP2 made verification mandatory. CP3 joined the roles, worksheet, and hook in a saved run folder. CP4 added the hand-off materials and browser UI.",
        "Say: Code fixes the order. The model does not choose what runs next. Every later stage reads saved evidence from the run folder."
    ], styles)
    stage(story, "2:05-2:55", "Kole", "Slide 5", "Verification", [
        "Say: The verifier checks quoted numbers against saved filing lines, XBRL facts, and deterministic calculations. The final report preserves a verification record so a reader can inspect support and corrections.",
        "Say: If an input is missing, the desk states the limit rather than inserting an estimate."
    ], styles)
    stage(story, "2:55-4:10", "Alex", "Slides 6-7", "Unique analysis features", [
        "Say: Relative value selects filing-named or catalog peers. SEC facts and LSEG prices validate any calculated peer comparison. Yahoo can discover candidates, but unvalidated rows cannot change the worksheet action.",
        "Say: The guidance monitor separates an explicit filed result versus an earlier guidance midpoint from general outlook language.",
        "Say: The Bull, Base, and Bear matrix creates next-filing conditions from annual growth, margin, cash conversion, and debt evidence. It does not forecast a price or replace the worksheet.",
        "Say: The report explains the business mechanism behind a number: demand, pricing, mix, cost, capacity, or management action."
    ], styles)
    stage(story, "4:10-4:35", "Douglas", "Slide 8", "Prepared case transition", [
        "Say: We now show the same structure on Lululemon, a company we prepared in advance. We will then return to the unfamiliar live ticker."
    ], styles)
    story.append(PageBreak())
    story += [p("Prepared Lululemon walk-through", styles["h1"])]
    stage(story, "4:35-5:45", "Douglas", "Slide 9", "Lululemon operating case", [
        "Say: Lululemon gives us a useful tension. Q2 FY2026 revenue fell 4% to $2.4 billion and comparable sales fell 9%, showing near-term demand pressure.",
        "Say: The annual filing still showed a 19.9% operating margin and cash conversion of 1.01 times. The desk keeps both facts visible rather than calling the business simply strong or weak.",
        "Say: The worksheet used the saved LSEG filing-time close of $121.77 and its declared low owner-cash-flow value of $264.15 per share. It produced Buy under that defined method. This is an evidence-bounded worksheet result, not a price target."
    ], styles)
    stage(story, "5:45-6:55", "Alex", "Slide 10", "Lululemon monitors", [
        "Say: The operating context is cautionary because the saved outlook contains a stated revenue decline. The formal guidance monitor remains neutral because it cannot match a reported metric, period, units, and prior guidance midpoint.",
        "Say: The peer module selected athletic-apparel names. Lululemon traded below the validated peer set on the saved trailing P/E comparison. That is supportive context, not a replacement for the worksheet value range.",
        "Say: The thesis matrix tells the client what must happen next. Revenue recovery, margin preservation, and cash conversion at or above 1.00 times support the case. Negative comparable growth, a greater than 2-point margin decline, cash conversion below 1.00 times, or negative free cash flow weaken it."
    ], styles)
    stage(story, "6:55-7:35", "Kole", "Slide 11", "Limits", [
        "Say: The Lululemon case proves the evidence chain and report structure. It does not validate a return forecast or claim that one valuation range is universally correct.",
        "Say: The final action remains with the worksheet. Guidance, peers, and the scenario matrix add investor context and make the next review testable."
    ], styles)
    stage(story, "7:35-9:30", "Kole and Douglas", "Return to browser UI", "Live ticker demonstration", [
        "Open the saved live run from the UI. Start with the final client brief, then open the final Markdown report.",
        "Point out the filing inventory, verification record, one business driver, the worksheet action, and one evidence limit or next-filing monitor.",
        "If the run is still processing, show the run progress and saved artifacts. Do not claim a final action before the worksheet and final report complete.",
        "If LSEG or the model provider fails, show the visible error, explain the saved-evidence rule, and use the permitted retry."
    ], styles)
    stage(story, "9:30-10:00", "All", "Closing", "Close", [
        "Say: Team Ledger gives the client a repeatable filing-to-decision process, a visible verification record, and operating monitors for the next filing.",
        "Say: We are ready for questions on the evidence, valuation inputs, peer controls, or the live run."
    ], styles)
    story += [p("Live demonstration checklist", styles["h1"])]
    for line in [
        "LSEG Workspace Desktop is open and signed in.",
        "The browser UI is open at the local Streamlit address.",
        "The current repository branch includes the latest pushed commit.",
        "The prepared Lululemon report and Slide 9 are open in separate tabs.",
        "Each presenter can explain their part and the final worksheet action.",
        "Do not present any report as financial advice."
    ]:
        story.append(p(f"&bull; {line}", styles["bullet"]))
    story.append(Spacer(1, 6))
    story.append(p("This is a learning exercise, not financial advice. AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours. Any remaining errors are our own.", styles["small"]))
    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)


if __name__ == "__main__":
    main()
