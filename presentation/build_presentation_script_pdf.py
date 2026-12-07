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
             p("Start the instructor-selected ticker in the browser UI before Slide 1. Leave the run active in the background. Present the desk and the prepared Lululemon example while it works. Return to the live result after Slide 12.", styles["body"]),
             p("Timing and speaking notes", styles["h1"])]

    stage(story, "0:00-0:30", "Douglas", "Before Slide 1", "Start the live run", [
        "Action: Before Slide 1, open LSEG Workspace Desktop, confirm that it is signed in, and open the desk UI. When the instructor gives the ticker, enter it and select Run desk.",
        "Say exactly: While the desk runs on the company chosen today, we will show the controls and outputs on a prepared example. At the end, we will return to the live run and inspect the same evidence chain on a company we did not choose."
    ], styles)
    stage(story, "0:30-1:10", "Douglas", "Slides 1-2", "Client question", [
        "Say exactly: Team Ledger is an equity-research desk for an absolute-return investor. It asks a narrow question: do saved SEC filings and the filing-time market price support a view that the company appears worth more or less than the price?",
        "Say exactly: We separate explanation from action. The agent team explains the business drivers, the verifier checks support, and the deterministic worksheet alone produces Buy, Hold, or Sell. That division keeps an interesting narrative from silently changing the client action.",
        "Say exactly: The product is not trying to predict a stock-price path from a headline. It gives the client a documented decision process, shows the evidence used, and identifies the next filing facts that could strengthen or weaken the view."
    ], styles)
    stage(story, "1:10-2:05", "Douglas", "Slides 3-5", "Workflow and hand-off", [
        "Say exactly: In Checkpoint 1, we built the EDGAR reader and the four research roles. In Checkpoint 2, we made verification mandatory. In Checkpoint 3, we joined the roles, the worksheet, and the hook into one saved run folder. In Checkpoint 4, we added the browser UI, product manual, live record, and hand-off materials.",
        "Say exactly: The orchestration is code, not a model choice. The desk saves the filing packet first. The team reads that packet. The worksheet reads the saved run. The hook checks each output. This prevents two stages from using different versions of a filing.",
        "Say exactly: This workflow chart shows each saved file hand-off. A ticker goes directly to the agent team. A screen request first calls the spinoff seeker, then the same agent-team path. The final report retains the verified team report, worksheet decision, and additive evidence modules in one run folder.",
        "Say exactly: The four roles are Research Analyst, Financial Analyst, Investment Advisor, and Strategy Manager. The Strategy Manager checks whether the business, financial, and recommendation sections agree before the mandatory verifier reviews the result."
    ], styles)
    stage(story, "2:05-2:55", "Kole", "Slide 6", "Verification", [
        "Say exactly: The verifier checks every supported number against a saved filing line, an SEC XBRL fact, or a deterministic calculation. The verification record stays in the final report, so a client can see the support and any correction rather than taking the report on trust.",
        "Say exactly: Missing evidence is not filled with a model estimate. The desk says not established, and it explains what filing evidence would be needed. That is a limitation, but it is more reliable than false precision.",
        "Say exactly: This is important because annual SEC facts, quarterly earnings-release figures, and adjusted metrics can describe different periods and definitions. The verifier does not make that accounting-comparability problem disappear, but it makes the source and calculation visible for review."
    ], styles)
    stage(story, "2:55-4:10", "Alex", "Slides 7-8", "Unique analysis features", [
        "Say exactly: Our first unique feature is relative value. It selects filing-named or catalog peers, then validates the comparison with SEC annual facts and LSEG prices. Yahoo Finance can only discover candidates; an unvalidated candidate cannot alter the worksheet action.",
        "Say exactly: Our second feature is the guidance credibility monitor. It distinguishes a specific reported result versus a prior guidance midpoint from ordinary management outlook. That keeps us from calling a vague statement a beat, miss, raise, or cut.",
        "Say exactly: Our third feature is a filing-bounded Bull, Base, and Bear matrix. It turns annual growth, margin, cash conversion, and debt data into conditions to test in the next filing. It is not a probability forecast and it does not replace the valuation worksheet.",
        "Say exactly: Across all three features, our aim is business context. We explain whether demand, pricing, mix, cost, capacity, or management action is behind the financial result.",
        "Say exactly: These modules are deliberately additive. A peer P/E cannot overwrite the owner-cash-flow worksheet, and general guidance language cannot become a fabricated beat or miss. They improve the investor discussion while preserving one authoritative action."
    ], styles)
    stage(story, "4:10-4:35", "Douglas", "Slide 9", "Prepared case transition", [
        "Say exactly: We will now show the same structure on Lululemon, a company we prepared in advance. This lets us explain the evidence in detail. Then we will return to the unfamiliar ticker to show that the process is general."
    ], styles)
    story.append(PageBreak())
    story += [p("Prepared Lululemon walk-through", styles["h1"])]
    stage(story, "4:35-5:45", "Douglas", "Slide 10", "Lululemon operating case", [
        "Say exactly: Lululemon gives us a useful tension. In the saved second-quarter release, revenue declined 4% to $2.4 billion and comparable sales declined 9%. That is clear near-term demand pressure, and the report does not hide it.",
        "Say exactly: At the same time, the annual filing showed a 19.9 percent operating margin and cash conversion of 1.01 times. The desk keeps both facts visible. It does not reduce the business to one positive or negative headline.",
        "Say exactly: For the client action, the worksheet used the saved LSEG filing-time close of $121.77 and a conservative low value of $145.47 per share. It selected the lower of the two filing-derived cash-flow anchors, then applied the fixed 6 percent capitalization rate. The price was more than 15 percent below that anchor, and four annual financial-strength signals were established. Under the stated policy, it returned Buy. This is an evidence-bounded result, not a price target or a guarantee of return.",
        "Say exactly: The important investor lesson is the disagreement. Valuation and peers are supportive, but current demand and guidance are weak. An external provider snapshot classified the consensus as Hold. We show that difference, then explain it: the desk action follows its saved filing-time price, conservative cash-flow anchor, and strength gate, not a consensus target."
    ], styles)
    stage(story, "5:45-6:55", "Alex", "Slide 11", "Lululemon monitors", [
        "Say exactly: The operating context is cautionary. The saved outlook called for third-quarter revenue to decline 10 to 11 percent and full-year revenue to decline 5 to 7 percent. But the formal guidance monitor remains neutral because the saved filings do not let it match a later reported result to a prior midpoint with the same metric, period, and units.",
        "Say exactly: The peer module selected athletic-apparel names. Lululemon traded at 9.18 times trailing earnings, below the median 15.25 times for the two validated peers. That is supportive relative-value context. It is not a replacement for the worksheet because fiscal periods and business definitions differ.",
        "Say exactly: The thesis matrix makes the next review specific. Revenue recovery, a margin at or above 19.9 percent, and cash conversion at or above 1.00 times support the case. Negative comparable growth, a margin decline of more than two points, cash conversion below 1.00 times, or negative free cash flow weaken it.",
        "Say exactly: This is why we call the matrix filing-bounded. It does not tell the client which scenario will happen. It says exactly what must be observed in the next filing before we should say the original thesis is improving or deteriorating."
    ], styles)
    stage(story, "6:55-7:35", "Kole", "Slide 12", "Limits", [
        "Say exactly: The Lululemon case demonstrates the evidence chain and the report structure. It does not validate a return forecast, and it does not claim that this valuation range works for every company.",
        "Say exactly: The final action remains with the worksheet. Guidance, peers, and the scenario matrix add investor context and make the next review testable. If those modules disagree or evidence is missing, they do not force a different action."
    ], styles)
    stage(story, "7:35-9:30", "Kole and Douglas", "Return to browser UI", "Live ticker demonstration", [
        "Say exactly: We will now return to the live ticker. This company was not selected in advance, so the result is the test of whether the desk is general.",
        "Action: Open the final client brief first, then the full report. Point to the filing inventory, verification record, one business driver, the worksheet action, and one evidence limit or next-filing monitor.",
        "Say exactly after the report opens: The first line names the filings the desk actually read. The verification record shows which numeric claims were checked. The worksheet gives the authoritative action, and the add-on modules explain the evidence that we will monitor next.",
        "If the run is still processing, say exactly: The desk has saved the filing packet and is completing the role and worksheet stages. We will not claim a client action until the worksheet and final report are complete.",
        "If LSEG or the model provider fails, say exactly: The visible failure is a data or provider limit. The desk retains the saved filing evidence and reports the limit instead of manufacturing a recommendation. We will use the permitted retry."
    ], styles)
    stage(story, "9:30-10:00", "All", "Closing", "Close", [
        "Say exactly: Team Ledger gives the client a repeatable filing-to-decision process, a visible verification record, and operating monitors for the next filing. The goal is not certainty. The goal is a decision process that can be inspected, challenged, and repeated.",
        "Say exactly: Thank you. We are ready for questions on the evidence, valuation inputs, peer controls, guidance monitor, scenario matrix, or the live run."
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
