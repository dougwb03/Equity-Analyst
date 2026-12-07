import pptxgen from '../.presentation-build/node_modules/pptxgenjs/dist/pptxgen.cjs.js';
import { fileURLToPath } from 'node:url';

const out = fileURLToPath(new URL('.', import.meta.url));
const pptx = () => {
  const p = new pptxgen();
  p.layout = 'LAYOUT_WIDE';
  p.author = 'Team Ledger — FIN 67110';
  p.subject = 'Evidence-bounded equity research desk';
  p.company = 'Purdue University — FIN 67110';
  p.lang = 'en-US';
  p.theme = {
    headFontFace: 'Aptos Display', bodyFontFace: 'Aptos', lang: 'en-US'
  };
  p.defineLayout({ name: 'CUSTOM_WIDE', width: 13.333, height: 7.5 });
  p.layout = 'CUSTOM_WIDE';
  return p;
};

const C = { navy: '102A43', teal: '007C83', mint: 'D9F2EF', cream: 'F7F4EE', ink: '17202A', slate: '52616B', coral: 'E98B73', line: 'C7D2D9', white: 'FFFFFF', green: '0D7A5F', gold: 'C89628' };
const S = { rect: 'rect', roundRect: 'roundRect', arc: 'arc', ellipse: 'ellipse', line: 'line' };
const W = 13.333, H = 7.5;

function base(p, slide, section = 'TEAM LEDGER  |  FIN 67110') {
  slide.background = { color: C.cream };
  slide.addShape(S.rect, { x: 0, y: 0, w: W, h: 0.16, fill: { color: C.teal }, line: { color: C.teal } });
  slide.addText(section, { x: 0.55, y: 7.08, w: 5.2, h: 0.18, fontFace: 'Aptos', fontSize: 6.5, color: C.slate, margin: 0 });
  slide.addText('Learning exercise, not financial advice.', { x: 8.3, y: 7.08, w: 4.45, h: 0.18, fontFace: 'Aptos', fontSize: 6.5, color: C.slate, align: 'right', margin: 0 });
}
function title(slide, text, sub = '') {
  slide.addText(text, { x: 0.62, y: 0.5, w: 11.9, h: 0.5, fontFace: 'Aptos Display', fontSize: 26, bold: true, color: C.navy, margin: 0, breakLine: false, fit: 'shrink' });
  if (sub) slide.addText(sub, { x: 0.64, y: 1.05, w: 11.5, h: 0.28, fontSize: 11, color: C.slate, margin: 0, fit: 'shrink' });
}
function pill(slide, text, x, y, w, color = C.teal) {
  slide.addShape(S.roundRect, { x, y, w, h: 0.34, rectRadius: 0.08, fill: { color }, line: { color } });
  slide.addText(text, { x: x + 0.08, y: y + 0.065, w: w - 0.16, h: 0.17, fontSize: 7.5, bold: true, color: C.white, align: 'center', margin: 0, fit: 'shrink' });
}
function bulletBlock(slide, heading, items, x, y, w, h, accent = C.teal) {
  slide.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line, transparency: 30 } });
  slide.addShape(S.rect, { x, y, w: 0.07, h, fill: { color: accent }, line: { color: accent } });
  slide.addText(heading, { x: x + 0.28, y: y + 0.22, w: w - 0.42, h: 0.28, fontSize: 15, bold: true, color: C.navy, margin: 0, fit: 'shrink' });
  const runs = [];
  items.forEach((t, i) => { runs.push({ text: t, options: { bullet: { indent: 12 }, hanging: 3, breakLine: i < items.length - 1 } }); });
  slide.addText(runs, { x: x + 0.3, y: y + 0.7, w: w - 0.5, h: h - 0.88, fontSize: 11.5, color: C.ink, breakLine: false, valign: 'top', margin: 0.02, paraSpaceAfterPt: 8, fit: 'shrink' });
}
function metric(slide, label, value, note, x, y, w, accent = C.teal) {
  slide.addShape(S.roundRect, { x, y, w, h: 1.07, rectRadius: 0.06, fill: { color: C.white }, line: { color: C.line, transparency: 35 } });
  slide.addShape(S.rect, { x, y, w: 0.07, h: 1.07, fill: { color: accent }, line: { color: accent } });
  slide.addText(label.toUpperCase(), { x: x + 0.21, y: y + 0.18, w: w - 0.35, h: 0.15, fontSize: 7, bold: true, color: C.slate, charSpacing: 1.1, margin: 0, fit: 'shrink' });
  slide.addText(value, { x: x + 0.21, y: y + 0.4, w: w - 0.35, h: 0.29, fontSize: 18, bold: true, color: C.navy, margin: 0, fit: 'shrink' });
  slide.addText(note, { x: x + 0.21, y: y + 0.75, w: w - 0.35, h: 0.15, fontSize: 7.5, color: C.slate, margin: 0, fit: 'shrink' });
}
function addDisclosure(slide) {
  slide.addText('AI assistance: OpenAI Agents SDK, SEC EDGAR, LSEG Data Library, and Codex. We verified the sources ourselves; the judgments are ours. Any remaining errors are our own.', { x: 0.65, y: 6.63, w: 12.0, h: 0.25, fontSize: 6.5, color: C.slate, margin: 0, fit: 'shrink', align: 'center' });
}

function mainDeck() {
  const p = pptx();
  // 1
  let s = p.addSlide(); base(p, s); s.addShape(S.rect, { x: 0, y: 0.16, w: W, h: 6.9, fill: { color: C.navy }, line: { color: C.navy } });
  s.addShape(S.arc, { x: 8.55, y: 0.9, w: 4.4, h: 4.4, adjustPoint: 0.25, line: { color: C.teal, width: 3, transparency: 15 }, rotate: 20 });
  s.addShape(S.arc, { x: 9.2, y: 1.55, w: 3.1, h: 3.1, adjustPoint: 0.25, line: { color: C.coral, width: 2, transparency: 15 }, rotate: 40 });
  pill(s, 'FIN 67110  •  TEAM LEDGER', 0.75, 0.85, 2.4, C.teal);
  s.addText('An evidence-bounded\nequity research desk', { x: 0.75, y: 1.55, w: 7.5, h: 1.35, fontFace: 'Aptos Display', fontSize: 32, bold: true, color: C.white, margin: 0, breakLine: false, fit: 'shrink' });
  s.addText('Built for an absolute-return investor: filings first, business context second, and a traced client view last.', { x: 0.78, y: 3.25, w: 6.9, h: 0.6, fontSize: 16, color: 'D9E5EA', margin: 0, fit: 'shrink' });
  s.addText('Douglas Buckeridge  •  Alex Lisitsas  •  Kole Williams', { x: 0.78, y: 5.75, w: 7.4, h: 0.25, fontSize: 11, bold: true, color: C.mint, margin: 0 });
  s.addText('Project presentation draft  |  December 2026', { x: 0.78, y: 6.18, w: 5.5, h: 0.2, fontSize: 9, color: 'AFC5C8', margin: 0 });
  addDisclosure(s);
  // 2
  s = p.addSlide(); base(p, s); title(s, 'The client question', 'Can a desk read filings correctly, explain the business reason behind the numbers, and state a traced view?');
  const stages = [['1','Saved SEC filings','10-K, 10-Q, 8-K and Exhibit 99.1'],['2','Agent team','Research, financial, investment and strategy roles'],['3','Worksheet + hook','Deterministic value inputs and refusal of unsupported numbers'],['4','Client outputs','Verified Markdown report and concise HTML brief']];
  stages.forEach((d,i)=>{ const x=0.7+i*3.1; s.addShape(S.roundRect,{x,y:2.0,w:2.55,h:2.55,rectRadius:0.08,fill:{color:C.white},line:{color:C.line}}); s.addShape(S.ellipse,{x:x+0.23,y:2.26,w:.5,h:.5,fill:{color:i===3?C.coral:C.teal},line:{color:i===3?C.coral:C.teal}}); s.addText(d[0],{x:x+.23,y:2.37,w:.5,h:.18,fontSize:10,bold:true,color:C.white,align:'center',margin:0}); s.addText(d[1],{x:x+.24,y:3.05,w:2.05,h:.37,fontSize:16,bold:true,color:C.navy,margin:0,fit:'shrink'}); s.addText(d[2],{x:x+.24,y:3.55,w:2.05,h:.62,fontSize:10,color:C.slate,margin:0,fit:'shrink'}); if(i<3)s.addText('→',{x:x+2.68,y:3.12,w:.25,h:.25,fontSize:22,bold:true,color:C.teal,margin:0,align:'center'}); });
  s.addText('Core rule: the worksheet is the sole authoritative Buy, Hold, or Sell decision. Add-ons explain context; they do not override that action.', { x:.78,y:5.35,w:11.75,h:.55,fontSize:16,bold:true,color:C.teal,align:'center',margin:0,fit:'shrink' });
  // 3
  s=p.addSlide(); base(p,s); title(s,'How the desk evolved', 'Each checkpoint added a guardrail, a hand-off, or a clearer proof of the result.');
  const cps=[['CP1','Read filings','Four roles and SEC/XBRL facts'],['CP2','Verify claims','Mandatory verifier; seeded-error tests; source marks'],['CP3','Join the desk','One command; saved run folder; worksheet and hook'],['CP4','Hand off the product','README, product manual, live record, browser UI and client brief']];
  cps.forEach((d,i)=>{ const x=.75+i*3.05; s.addShape(S.line,{x:x+.55,y:2.1,w:i<3?2.45:0,h:0,line:{color:C.teal,width:1.5,beginArrowType:'none',endArrowType:i<3?'triangle':'none'}}); s.addShape(S.ellipse,{x,y:1.75,w:1.1,h:1.1,fill:{color:i===3?C.coral:C.teal},line:{color:i===3?C.coral:C.teal}}); s.addText(d[0],{x:x,y:2.13,w:1.1,h:.2,fontSize:12,bold:true,color:C.white,align:'center',margin:0}); s.addText(d[1],{x:x-.22,y:3.15,w:1.55,h:.3,fontSize:15,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'}); s.addText(d[2],{x:x-.55,y:3.65,w:2.15,h:.62,fontSize:10,color:C.slate,align:'center',margin:0,fit:'shrink'}); });
  s.addShape(S.roundRect,{x:1.4,y:5.1,w:10.55,h:.72,rectRadius:.08,fill:{color:C.mint},line:{color:C.mint}}); s.addText('The result: a reproducible run folder where each later step reads saved evidence, rather than fetching or recomputing it again.',{x:1.7,y:5.33,w:9.95,h:.22,fontSize:13,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});
  // 4
  s=p.addSlide(); base(p,s); title(s,'One command, fixed order, saved evidence', 'Code fixes the order. No model chooses the next pipeline step.');
  const flow=[['SEC EDGAR','10-K • 10-Q • 8-K'],['Agent team','four roles + verifier'],['Worksheet','value inputs + action'],['Hook','number/source guard'],['Client outputs','Markdown evidence + HTML brief']];
  flow.forEach((d,i)=>{const x=.65+i*2.55;s.addShape(S.roundRect,{x,y:2.2,w:2.05,h:1.3,rectRadius:.06,fill:{color:i===4?C.navy:C.white},line:{color:i===4?C.navy:C.line}});s.addText(d[0],{x:x+.13,y:2.53,w:1.78,h:.25,fontSize:14,bold:true,color:i===4?C.white:C.navy,align:'center',margin:0,fit:'shrink'});s.addText(d[1],{x:x+.15,y:2.91,w:1.75,h:.2,fontSize:8.5,color:i===4?'D9E5EA':C.slate,align:'center',margin:0,fit:'shrink'});if(i<4)s.addText('→',{x:x+2.11,y:2.61,w:.33,h:.3,fontSize:20,bold:true,color:C.teal,margin:0,align:'center'});});
  bulletBlock(s,'Run folder = the contract',['Filing texts, facts, role outputs, market data, worksheet, and verification artifacts remain together.','The full Markdown report names every filing it read.','The HTML brief summarizes the saved decision and monitor signals without changing the action.'],.8,4.35,11.7,1.65,C.teal);
  // 5
  s=p.addSlide(); base(p,s); title(s,'Desk workflow and file hand-offs', 'The product-manual diagram shows the fixed order from client input to the final report.');
  const topFlow=[
    ['Client input','ticker or screen'],
    ['desk.py','fixed code order'],
    ['Agent team','saved filings + facts'],
    ['Strategy Manager','cross-role review'],
    ['Verifier','verified_report.md']
  ];
  const bottomFlow=[
    ['Worksheet','market data + value range'],
    ['Worksheet hook','source check'],
    ['Client decision','Buy, Hold, or Sell'],
    ['Add-on analysis','peers, guidance, thesis'],
    ['Final hook + report','final_desk_report.md']
  ];
  const chartNode=(label,note,x,y,accent,final=false)=>{
    s.addShape(S.roundRect,{x,y,w:2.12,h:.78,rectRadius:.06,fill:{color:final?C.navy:C.white},line:{color:final?C.navy:C.line,width:1}});
    s.addShape(S.rect,{x,y,w:.07,h:.78,fill:{color:accent},line:{color:accent}});
    s.addText(label,{x:x+.18,y:y+.16,w:1.78,h:.19,fontSize:10.5,bold:true,color:final?C.white:C.navy,align:'center',margin:0,fit:'shrink'});
    s.addText(note,{x:x+.18,y:y+.44,w:1.78,h:.13,fontSize:6.8,color:final?'D9E5EA':C.slate,align:'center',margin:0,fit:'shrink'});
  };
  const chartXs=[.55,3.12,5.69,8.26,10.83];
  topFlow.forEach((d,i)=>chartNode(d[0],d[1],chartXs[i],1.75,i===4?C.coral:C.teal,i===4));
  bottomFlow.forEach((d,i)=>chartNode(d[0],d[1],chartXs[i],4.35,i===4?C.coral:(i===3?C.gold:C.teal),i===4));
  for(let i=0;i<4;i++){
    s.addShape(S.line,{x:chartXs[i]+2.14,y:2.14,w:.92,h:0,line:{color:C.teal,width:1.4,beginArrowType:'none',endArrowType:'triangle'}});
    s.addShape(S.line,{x:chartXs[i]+2.14,y:4.74,w:.92,h:0,line:{color:C.teal,width:1.4,beginArrowType:'none',endArrowType:'triangle'}});
  }
  s.addShape(S.line,{x:11.89,y:2.56,w:0,h:1.37,line:{color:C.teal,width:1.4,beginArrowType:'none',endArrowType:'triangle'}});
  s.addShape(S.roundRect,{x:.67,y:3.02,w:2.25,h:.63,rectRadius:.05,fill:{color:C.mint},line:{color:C.teal,transparency:25}});
  s.addText('Screen-only branch: SEC Spinoff Seeker writes a registry and ranked screen before the agent team.',{x:.83,y:3.19,w:1.92,h:.22,fontSize:7.4,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});
  s.addShape(S.line,{x:1.61,y:2.57,w:0,h:.38,line:{color:C.teal,width:1.1,dash:'dash',beginArrowType:'none',endArrowType:'triangle'}});
  s.addText('Each arrow is a saved file hand-off. The final report retains the verified team report, worksheet action, and post-report evidence modules.',{x:.92,y:5.82,w:11.5,h:.25,fontSize:11.5,bold:true,color:C.teal,align:'center',margin:0,fit:'shrink'});
  // 6
  s=p.addSlide(); base(p,s); title(s,'Verification is part of the product', 'A report is useful only if a reader can inspect the evidence behind it.');
  bulletBlock(s,'What we verify',['Exact SEC filing-line citations for reported figures','XBRL fact matching for annual financial data','Deterministic ratio checks for calculations','A hook that refuses unsupported numeric output','Semantic review when the model response is available'],.72,1.65,5.95,4.65,C.teal);
  s.addShape(S.roundRect,{x:7.05,y:1.65,w:5.45,h:4.65,rectRadius:.06,fill:{color:C.navy},line:{color:C.navy}});s.addText('Final report\nverification record',{x:7.45,y:2.05,w:4.65,h:.75,fontSize:21,bold:true,color:C.white,align:'center',margin:0,fit:'shrink'});s.addText('Number  •  Mark  •  Code check  •  Source  •  Correction',{x:7.6,y:3.05,w:4.35,h:.25,fontSize:10,bold:true,color:C.mint,align:'center',margin:0,fit:'shrink'});s.addShape(S.line,{x:7.55,y:3.55,w:4.45,h:0,line:{color:C.teal,width:1}});s.addText('The desk preserves an evidence limit when facts are missing. It does not treat missing data as a positive signal.',{x:7.65,y:4.1,w:4.2,h:.75,fontSize:14,color:'D9E5EA',align:'center',valign:'mid',margin:0.02,fit:'shrink'});s.addText('“Not established” is an honest result.',{x:7.65,y:5.35,w:4.2,h:.25,fontSize:12,bold:true,color:C.coral,align:'center',margin:0});
  // 7
  s=p.addSlide(); base(p,s); title(s,'Unique analysis features', 'Each feature uses saved evidence and leaves the worksheet action unchanged.');
  bulletBlock(s,'Relative Value Test',['Starts with filing-named or catalog peers, then uses Yahoo Finance only for candidate discovery when needed.','Uses SEC annual facts and LSEG filing-time prices for validated P/E comparisons.','Labels unvalidated peer rows and keeps them outside the calculation.'],.6,1.55,3.95,4.85,C.teal);
  bulletBlock(s,'Guidance Credibility Monitor',['Reads the current and prior Exhibit 99.1 releases for raised, lowered, reaffirmed, or disclosed guidance.','Calls a result-versus-guidance outcome only when metric, period, units, and result match.','Keeps a general outlook statement as a disclosure signal rather than a forecast.'],4.7,1.55,3.95,4.85,C.coral);
  bulletBlock(s,'Bull / Base / Bear Matrix',['Sets next-filing conditions from saved annual growth, margin, cash conversion, and debt-to-free-cash-flow evidence.','Shows monitor thresholds that can confirm or weaken the operating thesis.','Keeps the worksheet action as the base case.'],8.8,1.55,3.95,4.85,C.gold);
  // 8
  s=p.addSlide(); base(p,s); title(s,'Business context comes before the conclusion', 'Numbers are the foundation. The report explains the commercial mechanism behind them.');
  const row=[['Demand','What changed in transactions, backlog, ARR, bookings, or comparable sales?'],['Economics','What changed in pricing, mix, gross margin, operating leverage, or cost base?'],['Strategy','What management action, capacity change, product cycle, or acquisition may alter the next filing?'],['Risk','What observable metric could weaken the thesis?']];
  row.forEach((r,i)=>{const y=1.55+i*1.13;s.addShape(S.roundRect,{x:.8,y,w:2.1,h:.75,rectRadius:.05,fill:{color:i%2?C.mint:C.white},line:{color:C.line,transparency:35}});s.addText(r[0],{x:1.05,y:y+.24,w:1.6,h:.22,fontSize:14,bold:true,color:C.navy,align:'center',margin:0});s.addText(r[1],{x:3.2,y:y+.14,w:8.9,h:.43,fontSize:13,color:C.ink,margin:0,fit:'shrink'});});
  s.addText('This is the desk’s differentiator: a filing-cited analyst narrative that links operating drivers to the client’s decision and next monitor.',{x:.95,y:6.25,w:11.4,h:.3,fontSize:13,bold:true,color:C.teal,align:'center',margin:0,fit:'shrink'});
  // 9
  s=p.addSlide(); base(p,s); title(s,'Presentation flow', 'The live run starts first. The team then explains the desk before returning to the completed result.');
  const plan=[['01','Start the live run','Use the instructor’s ticker, Exhibit 99.1 link, and accepted time.'],['02','Explain the desk','Show the workflow, source controls, client brief, and three unique analysis features.'],['03','Return to the live report','Show the same output structure, sources, evidence limits, and worksheet action.']];
  plan.forEach((d,i)=>{const x=.85+i*4.15;s.addShape(S.roundRect,{x,y:1.85,w:3.5,h:3.1,rectRadius:.06,fill:{color:C.white},line:{color:C.line}});s.addText(d[0],{x:x+.27,y:2.18,w:.5,h:.26,fontSize:18,bold:true,color:C.coral,margin:0});s.addText(d[1],{x:x+.27,y:2.8,w:2.85,h:.45,fontSize:17,bold:true,color:C.navy,margin:0,fit:'shrink'});s.addText(d[2],{x:x+.27,y:3.55,w:2.8,h:.58,fontSize:11,color:C.slate,margin:0,fit:'shrink'});});
  s.addText('Team practice: Douglas manages the integration and live run; Alex explains peer-relative value; Kole explains verification and product readiness. All three members review the desk and can explain its full flow.',{x:.9,y:5.8,w:11.55,h:.48,fontSize:12,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});addDisclosure(s);
  // 10 - prepared LULU walk-through
  s=p.addSlide(); base(p,s,'TEAM LEDGER  |  PREPARED LULU WALK-THROUGH'); title(s,'Lululemon: a clear prepared case', 'Saved 10-K, 10-Q, Exhibit 99.1, and LSEG filing-time price. The worksheet action is evidence-bounded, not a forecast.');
  metric(s,'Q2 FY2026 revenue','$2.40B','4% lower year over year',.72,1.55,3.65,C.coral);
  metric(s,'Comparable sales','-9%','Americas demand pressure',4.84,1.55,3.65,C.coral);
  metric(s,'Annual operating margin','19.9%','FY2025 SEC facts',8.96,1.55,3.65,C.teal);
  bulletBlock(s,'Why this is our prepared walk-through',['The report identifies a real tension: annual profitability and cash conversion remain strong while the recent release shows softer comparable sales.','The worksheet records a $121.77 filing-time regular-way close and a $145.47 conservative low value per share, using the lower filing-derived cash-flow anchor.','The worksheet action is Buy because the price is at least 15% below that anchor and four annual financial-strength signals are established.'],.72,3.25,11.88,2.55,C.teal);
  s.addText('Source: saved LULU 10-K, 10-Q, Exhibit 99.1, worksheet, and LSEG market-data file.',{x:.85,y:6.05,w:11.6,h:.2,fontSize:8.5,color:C.slate,align:'center',margin:0,fit:'shrink'});
  // 11 - what supports and what could weaken it
  s=p.addSlide(); base(p,s,'TEAM LEDGER  |  PREPARED LULU WALK-THROUGH'); title(s,'Lululemon: support, tension, and monitor', 'This is how the desk turns reported operating evidence into an investor discussion without treating guidance as a prediction.');
  bulletBlock(s,'Support',['FY2025 revenue was $11.10B, with 4.9% annual growth.','Annual operating margin was 19.9%.','Cash from operations was 1.01x reported net income.'],.72,1.6,3.8,3.9,C.teal);
  bulletBlock(s,'Tension',['Q2 net revenue decreased 4% and comparable sales decreased 9%.','FY2026 outlook calls for a 5% to 7% revenue decline.','The guidance monitor stays neutral because it cannot match a comparable reported result to a prior midpoint.'],4.78,1.6,3.8,3.9,C.coral);
  bulletBlock(s,'Cross-check and monitor',['Selected peer median P/E was 15.25x versus LULU at 9.18x. Fiscal definitions still limit the comparison.','The external provider snapshot was Hold. The desk records the difference because its fixed cash-flow anchor and strength gate support Buy.','Bull: recover revenue growth while preserving margin and cash conversion. Bear: growth remains below zero, margin falls by more than 2 points, cash conversion falls below 1.00x, or FCF proxy turns negative.'],8.84,1.6,3.8,3.9,C.gold);
  s.addText('The decision stays with the worksheet. Guidance, peers, and the thesis matrix add context and specific conditions to monitor.',{x:.9,y:6.03,w:11.5,h:.25,fontSize:12,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});
  // 12 - evidence limits and live transition
  s=p.addSlide(); base(p,s,'TEAM LEDGER  |  PREPARED LULU WALK-THROUGH'); title(s,'What the LULU case proves - and what it does not', 'The prepared case demonstrates the workflow. The live run tests whether the same controls work on an unfamiliar issuer.');
  bulletBlock(s,'What it proves',['The desk preserves SEC and LSEG evidence in a single run folder.','The report separates operating explanation, valuation inputs, guidance context, and the final worksheet action.','A source or valuation limit appears as a stated limit rather than an invented claim.'],.72,1.6,5.8,3.9,C.teal);
  bulletBlock(s,'What it does not claim',['The owner-cash-flow range is not a price target.','A single peer or a Yahoo discovery row cannot establish relative undervaluation.','Guidance language is not a forecast or a verified beat/miss without matching periods, units, and results.'],6.78,1.6,5.8,3.9,C.coral);
  s.addShape(S.roundRect,{x:1.22,y:5.85,w:10.9,h:.58,rectRadius:.08,fill:{color:C.mint},line:{color:C.mint}});
  s.addText('Transition back to the live report: show the same evidence chain, action rule, and stated limits on the instructor-selected ticker.',{x:1.55,y:6.06,w:10.25,h:.18,fontSize:10.5,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});
  addDisclosure(s);
  return p;
}

const companyData = {
  ULTA: { name:'Ulta Beauty', color:C.teal, label:'Prepared candidate report', subtitle:'Consumer demand, comparable sales, margin, and raised guidance.',
    metrics:[['Q3 net sales','+7.8%','year over year'],['Comparable sales','+5.8%','Q3 FY2026'],['Operating income','+$345.6M','+11.7% year over year'],['Worksheet action','SELL','$636.45 price vs. $485.60 low value']],
    story:['Demand: comparable sales rose 5.8%; the filing also cites sales from new stores.','Economics: Q3 operating income increased 11.7% to $345.6M; gross margin was 40.5%.','Strategy: the saved release raised fiscal 2026 guidance; store, e-commerce, and supply-chain investment are key execution points.','Risk / monitor: comparable sales, traffic, margin, and capital spending in the next filing.'],
    addOns:['Guidance: raised/increased disclosure gives supportive context; a comparable score still needs matched target and result.','Peer-relative: one validated peer only; result is not established, so it does not change the worksheet action.','Thesis matrix: Bull = growth/margin/cash conversion sustain; Bear = negative growth, >2 ppt margin decline, or negative FCF proxy.'],
    choice:'Best prepared presentation case: the report has clear operating drivers, complete LSEG price data, and a high-conviction worksheet action.' },
  AAPL: { name:'Apple', color:C.coral, label:'Prepared candidate report', subtitle:'Scale, cash conversion, and a deliberately cautious steady-state valuation anchor.',
    metrics:[['FY revenue','$478.8B','+15.1% year over year'],['Operating margin','33.0%','FY2026'],['FCF proxy','$136.1B','CFO less capex'],['Worksheet action','SELL','$338.32 price vs. $187.14 low value']],
    story:['Demand: the saved release reported $114.5B Q4 revenue, up 12%, with iPhone and Services cited as drivers.','Economics: FY operating margin was 33.0%; cash conversion was 109.8%.','Strategy: product and services expansion supports the operating story; competition and component costs remain filing-cited risks.','Risk / monitor: revenue growth, Services and iPhone demand, margin, and cash conversion.'],
    addOns:['Guidance: not established because the saved release did not disclose comparable guidance.','Peer-relative: the report noted a P/E discount, but does not treat a discount alone as undervaluation.','Thesis matrix: next-filing conditions make the evidence testable without forecasting.'],
    choice:'Useful scale contrast, but it is less direct for a live walkthrough because its valuation output is intentionally a steady-state anchor only.' },
  CRWD: { name:'CrowdStrike', color:C.gold, label:'Prepared candidate report', subtitle:'Strong ARR and guidance context — with correct restraint where owner cash flow is negative.',
    metrics:[['FY revenue','$4.81B','+21.7% year over year'],['Operating income','-$293.3M','FY2026'],['FCF proxy','$1.31B','CFO less capex'],['Worksheet action','HOLD','positive capitalization value not computed']],
    story:['Demand: the saved report identifies 27% ARR growth and a record Q3 pipeline context.','Economics: annual operating income and net income were negative, while cash from operations stayed positive.','Strategy: the saved release cites the planned Zscaler acquisition and raised/increased guidance context.','Risk / monitor: ARR, retention, integration execution, operating margins, and owner cash flow.'],
    addOns:['Guidance: raised/increased disclosure is supportive context; it is not converted into a forecast.','Peer-relative: not established where target or peer P/E is unavailable.','Thesis matrix: gives Bull/Base/Bear next-filing conditions while preserving a Hold action.'],
    choice:'Strong example of evidence discipline: the desk does not force a positive value when its owner-cash-flow valuation input is negative.' }
};

function candidateDeck(ticker) {
  const d=companyData[ticker], p=pptx();
  let s=p.addSlide();base(p,s,`TEAM LEDGER  |  ${ticker} CANDIDATE`);s.addShape(S.rect,{x:0,y:.16,w:W,h:6.9,fill:{color:C.navy},line:{color:C.navy}});pill(s,d.label,.75,.83,2.25,d.color);s.addText(`${ticker} — ${d.name}`,{x:.75,y:1.65,w:8.0,h:.55,fontSize:32,bold:true,color:C.white,margin:0,fit:'shrink'});s.addText(d.subtitle,{x:.78,y:2.45,w:7.2,h:.45,fontSize:16,color:'D9E5EA',margin:0,fit:'shrink'});s.addShape(S.roundRect,{x:8.85,y:1.45,w:3.25,h:3.15,rectRadius:.08,fill:{color:C.white},line:{color:C.white}});s.addText('Candidate\nwalk-through',{x:9.2,y:2.18,w:2.55,h:.55,fontSize:22,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});s.addText('Use after the main desk overview.',{x:9.25,y:3.25,w:2.45,h:.3,fontSize:10,color:C.slate,align:'center',margin:0,fit:'shrink'});addDisclosure(s);
  s=p.addSlide();base(p,s,`TEAM LEDGER  |  ${ticker} CANDIDATE`);title(s,`${ticker}: saved evidence at a glance`,'Figures are from the saved final desk report and its cited SEC / LSEG evidence.');d.metrics.forEach((m,i)=>metric(s,m[0],m[1],m[2],.72+(i%2)*6.1,1.55+Math.floor(i/2)*1.45,5.78,d.color));bulletBlock(s,'Business reading',d.story,.72,4.75,11.85,1.62,d.color);
  s=p.addSlide();base(p,s,`TEAM LEDGER  |  ${ticker} CANDIDATE`);title(s,`${ticker}: what the decision means`,'The worksheet remains the only client action. The other modules provide context and next-filing tests.');bulletBlock(s,'Worksheet action',[d.metrics[3][1]+' — '+d.metrics[3][2]+'.','This action uses the saved valuation inputs, filing-time price when available, and deterministic conviction rule.','It is not a price target or an instruction to trade.'],.72,1.6,5.6,3.7,d.color);bulletBlock(s,'Three add-on insights',d.addOns,6.75,1.6,5.85,3.7,C.teal);s.addShape(S.roundRect,{x:1.4,y:5.75,w:10.5,h:.62,rectRadius:.08,fill:{color:C.mint},line:{color:C.mint}});s.addText('Investor use: read the action with the business drivers and next-filing monitors. Missing evidence stays a stated limit, not a hidden assumption.',{x:1.7,y:5.98,w:9.9,h:.2,fontSize:11.5,bold:true,color:C.navy,align:'center',margin:0,fit:'shrink'});
  s=p.addSlide();base(p,s,`TEAM LEDGER  |  ${ticker} CANDIDATE`);title(s,`${ticker}: presentation value and limits`,'Use the prepared case to show the desk’s structure; use the live run to prove it generalizes.');bulletBlock(s,'Why this report is useful',[d.choice,'It shows the evidence chain: filing → role analysis → verifier → worksheet action → monitors.','It provides a clear way to explain why an action is supported, limited, or not established.'],.72,1.55,5.85,3.95,d.color);bulletBlock(s,'What we will say out loud',['The report is a learning exercise, not financial advice.','The final action is an evidence-bounded output, not a forecast.','A human reader must assess period comparability and the stated limitations before relying on any conclusion.'],6.78,1.55,5.85,3.95,C.coral);addDisclosure(s);
  return p;
}

await mainDeck().writeFile({ fileName: `${out}Team_Ledger_Equity_Desk_Presentation.pptx` });
