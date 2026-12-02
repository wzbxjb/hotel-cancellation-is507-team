"""Build the IS507 final presentation in the midterm deck's visual style."""
import sys
from pptx import Presentation
from pptx.util import Emu, Pt, Inches
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from PIL import Image

ROOT = sys.argv[1]
OUT = sys.argv[2]
FIG = ROOT + "/final/figures/"

TEAL, NAVY, GREY, INK = "118A91", "13324C", "677988", "243748"
CORAL, GOLD, DARK = "E97852", "E9B963", "0B2238"
MINT, BLUSH, LINE, BG = "E5F3F2", "FCECE7", "D8E3E8", "F7F9FC"
RED, BROWN = "B94241", "8C4838"
FONT = "Aptos"


def rgb(h):
    return RGBColor.from_string(h)


prs = Presentation(sys.argv[3])  # midterm deck: reuse its theme and layout, drop its slides
sldIdLst = prs.slides._sldIdLst
for sldId in list(sldIdLst):
    prs.part.drop_rel(sldId.rId)
    sldIdLst.remove(sldId)
BLANK = prs.slide_layouts[0]


def box(s, x, y, w, h, fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, adj=0.0766):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = adj
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(1)
    else:
        sh.line.fill.background()
    return sh


def text(s, x, y, w, h, t, size, color=INK, bold=False, align=None, anchor=MSO_ANCHOR.TOP,
         spacing=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = t if isinstance(t, list) else [t]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align:
            p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        runs = ln if isinstance(ln, list) else [(ln, {})]
        for seg in runs:
            if isinstance(seg, str):
                seg = (seg, {})
            r = p.add_run()
            r.text = seg[0]
            f = r.font
            f.name = FONT
            f.size = Pt(seg[1].get("size", size))
            f.bold = seg[1].get("bold", bold)
            f.color.rgb = rgb(seg[1].get("color", color))
    return tb


PAGE = [1]


def header(s, n, kicker, title):
    PAGE[0] += 1
    n = PAGE[0]
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)
    box(s, 0, 0, 13.333, 0.09, TEAL, shape=MSO_SHAPE.RECTANGLE)
    text(s, 0.68, 0.28, 9, 0.24, kicker.upper(), 12, TEAL, True)
    text(s, 0.68, 0.66, 11.6, 0.7, title, 30.5, NAVY, True)
    text(s, 12.17, 0.28, 0.5, 0.3, f"{n:02d}", 12.5, GREY, align=PP_ALIGN.RIGHT)


def footer(s, t):
    text(s, 0.7, 7.13, 11.9, 0.2, t, 9.5, GREY)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


def picture(s, path, x, y, w=None, h=None):
    iw, ih = Image.open(path).size
    if w and h:  # fit inside the box, centred
        scale = min(w / iw, h / ih)
        pw, ph = iw * scale, ih * scale
        return s.shapes.add_picture(path, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2),
                                    Inches(pw), Inches(ph))
    return s.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))


def card(s, x, y, w, h, fill="FFFFFF", line=LINE):
    return box(s, x, y, w, h, fill, line)


def bullets(items, color=INK, size=17):
    return [[("•  ", {"color": TEAL, "bold": True}), (it, {})] for it in items]


# ---------------------------------------------------------------- 1. Title
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
box(s, 0, 0, 0.16, 7.5, CORAL, shape=MSO_SHAPE.RECTANGLE)
pill = box(s, 0.89, 0.69, 2.83, 0.37, TEAL, adj=0.5)
text(s, 0.99, 0.765, 2.63, 0.19, "IS 507  /  FINAL PROJECT", 10.7, "FFFFFF", True, PP_ALIGN.CENTER)
text(s, 0.88, 1.47, 11.6, 1.85, ["Which bookings will be canceled,", "and can we act on the scores?"],
     43.5, "FFFFFF", True)
text(s, 0.9, 3.6, 10.8, 0.52, "Hotel Cancellation Prediction  •  final results and recommendation", 20.5, "D6E4ED")
text(s, 0.9, 4.48, 11, 0.4, "Zhe Wang  ·  Zhengxuan Du     |     Group 16  ·  Fall 2026", 15.5, "A9C6D4")
ln = s.shapes.add_connector(1, Inches(1.0), Inches(5.56), Inches(11.9), Inches(5.56))
ln.line.color.rgb = rgb("4C7284")
ln.line.width = Pt(1.5)
for x, c, lab in [(1.0, GOLD, "Earlier bookings"), (5.15, TEAL, "A risk score"),
                  (9.37, CORAL, "Hold, pending a booking-time test")]:
    box(s, x, 5.4, 0.31, 0.31, c, shape=MSO_SHAPE.OVAL)
    text(s, x - 0.04, 5.94, 3.6, 0.34, lab, 17, "FFFFFF")
notes(s, "Title (a few seconds; fold into the next slide). Can earlier hotel bookings tell us which later "
         "bookings will be canceled or become no-shows, and which recorded variables carry the most "
         "information? This is a retrospective analysis, so we make prediction and association claims, "
         "not causal ones.")

# ---------------------------------------------------------------- D1. Problem and data
s = prs.slides.add_slide(BLANK)
header(s, 0, "Data and problem · 1 of 2", "Can earlier bookings flag later cancellations?")
card(s, 0.73, 1.45, 11.87, 1.05, MINT, None)
text(s, 0.98, 1.55, 11.4, 0.9, [
    [("Problem:  ", {"bold": True, "color": TEAL}), ("a reservation is not an occupied room; cancellations and no-shows blur occupancy.", {})],
    [("Task:  ", {"bold": True, "color": TEAL}), ("from a booking's recorded fields (X), predict the probability it is canceled or a no-show (Y = 1).", {})]],
    17, INK, spacing=6)
for i, (big, small) in enumerate([("119,390", "bookings; one row = one booking"),
                                  ("32", "columns; 12 used as features"),
                                  ("2", "hotels: Algarve resort, Lisbon city")]):
    x = 0.73 + i * 4.03
    card(s, x, 3.75, 3.85, 1.0)
    text(s, x + 0.24, 3.83, 3.5, 0.5, big, 28, NAVY, True)
    text(s, x + 0.24, 4.35, 3.5, 0.3, small, 14, GREY)
box(s, 0.73, 2.65, 11.87, 0.95, "FFFFFF", LINE)
box(s, 0.73, 2.65, 0.08, 0.95, NAVY, shape=MSO_SHAPE.RECTANGLE)
text(s, 0.98, 2.74, 11.45, 0.8, [
    [("Source:  ", {"bold": True, "color": NAVY}),
     ("Hotel Booking Demand dataset, Antonio, de Almeida & Nunes (2019), ", {}),
     ("Data in Brief", {"bold": True}), (" 22: 41-49.", {})],
    [("Property-management-system records, arrivals Jul 2015 – Aug 2017. CSV from TidyTuesday (2020-02-11); hash matches a fresh download.", {"size": 14, "color": GREY})]],
    16, INK, spacing=2)
card(s, 0.73, 4.95, 5.85, 1.85, "FFFFFF")
text(s, 0.98, 5.07, 5.4, 0.3, "HOW WE SCORE IT", 14.5, TEAL, True)
text(s, 0.98, 5.43, 5.4, 1.4, bullets([
    "Log Loss (primary): scores the probabilities",
    "ROC-AUC: ranking; 0.5 threshold only as a check",
    "Baseline: training cancellation rate, 30.75%"]), 15.5, spacing=4)
card(s, 6.75, 4.95, 5.85, 1.85, BLUSH, None)
text(s, 7.0, 5.07, 5.4, 0.3, "THE CATCH IN THIS ARCHIVE", 14.5, RED, True)
text(s, 7.0, 5.43, 5.4, 1.4, bullets([
    "No booking date: we use arrival date − lead time",
    "Fields rebuilt near arrival; outcome fields excluded",
    "Arrivals end Aug 2017: few long-lead 2017 bookings"]), 15.5, spacing=4)
footer(s, "doi.org/10.1016/j.dib.2018.11.126  •  github.com/rfordatascience/tidytuesday (2020-02-11). Claims are predictive associations for two hotels, not causal effects.")
notes(s, "Data and problem, part 1 (about 1:00). Can earlier hotel bookings tell us which later bookings will be "
         "canceled or become no-shows? A reservation is not an occupied room. The data are 119,390 anonymized booking "
         "records from two Portuguese hotels, published by Antonio and colleagues in 2019; one row is one booking. "
         "Cancellations and no-shows are the positive class. We score probabilities with Log Loss against a constant "
         "baseline. The catch: there is no booking-creation date, so we use arrival date minus lead time, and some "
         "fields were rebuilt near arrival. This is a retrospective analysis: prediction and association, not causes.")

# ---------------------------------------------------------------- D2. Split and labels
s = prs.slides.add_slide(BLANK)
header(s, 0, "Data and problem · 2 of 2", "Split by booking date; label only what was knowable")
splits = [("TRAIN", TEAL, "39,865", "Jul 2015 – Jun 2016 · fit"),
          ("VALIDATE", NAVY, "26,572", "Jul – Dec 2016 · tune"),
          ("TEST¹", CORAL, "22,869", "Jan – May 2017 · score once")]
for i, (k, c, n, when) in enumerate(splits):
    x = 0.73 + i * 4.03
    card(s, x, 1.45, 3.85, 1.3)
    box(s, x, 1.45, 3.85, 0.09, c, shape=MSO_SHAPE.RECTANGLE)
    text(s, x + 0.23, 1.63, 1.6, 0.3, k, 14, c, True)
    text(s, x + 0.23, 1.95, 2.0, 0.5, n, 28, NAVY, True)
    text(s, x + 0.23, 2.42, 3.5, 0.3, when, 13.5, GREY)
text(s, 0.75, 2.95, 11.8, 0.4, "Training cutoff July 1, 2016: do the kept rows carry the true label? Cancellation rate by lead time:", 16, INK)
cd = CategoryChartData()
cd.categories = ["0-7", "8-30", "31-90", "91-180", ">180"]
cd.add_series("All training-window bookings, outcomes known", (0.101, 0.265, 0.357, 0.432, 0.542))
cd.add_series("Kept for training (stay over by July 1)", (0.100, 0.264, 0.356, 0.456, 0.540))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(3.3), Inches(7.4), Inches(3.75), cd)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.TOP
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(11)
ch.legend.font.name = FONT
ch.font.name = FONT
ch.font.size = Pt(12)
ch.font.color.rgb = rgb(INK)
for ser, c in zip(ch.series, ["A9B8C2", TEAL]):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = rgb(c)
plot = ch.plots[0]
plot.gap_width = 60
plot.overlap = 0
va = ch.value_axis
va.maximum_scale = 1.0
va.minimum_scale = 0
va.major_unit = 0.25
va.tick_labels.number_format = "0%"
va.tick_labels.number_format_is_linked = False
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = rgb(LINE)
va.format.line.fill.background()
ca = ch.category_axis
ca.has_title = True
ca.axis_title.text_frame.text = "Lead time (days)"
ca.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
ca.axis_title.text_frame.paragraphs[0].runs[0].font.bold = False
ca.format.line.color.rgb = rgb(LINE)
for ser, v in zip(ch.series, ["54%", "54%"]):
    lab = ser.points[4].data_label
    lab.has_text_frame = True
    lab.text_frame.text = v
    lab.position = XL_LABEL_POSITION.OUTSIDE_END
    lab.text_frame.paragraphs[0].runs[0].font.bold = True

card(s, 8.3, 3.4, 4.28, 1.6, MINT, None)
text(s, 8.52, 3.52, 3.9, 0.3, "TRAINING RULE", 14.5, TEAL, True)
text(s, 8.52, 3.88, 3.9, 1.1, ["Train on stays already over by July 1, 2016: 39,865 of 57,475 bookings."], 15.5, INK, spacing=4)
card(s, 8.3, 5.15, 4.28, 1.8, "FFFFFF", LINE)
text(s, 8.52, 5.27, 3.9, 0.3, "WHY DATES, NOT OUTCOMES", 14.5, NAVY, True)
text(s, 8.52, 5.63, 3.9, 1.3, ["Cancellations are known early, check-outs only at the end. A date rule treats both alike."],
     15.5, INK, spacing=4)
footer(s, "Validation and test labels read Oct 1, 2017: every booking scored (Jan 1 would drop 12,484 of 26,572).  ¹ The midterm already scored this window once; it is a second look.")
notes(s, "Data and problem, part 2 (about 1:00). We split by booking date: train, validation, test; tune on validation, score the test once. The split is chronological on purpose: the model is meant to predict bookings that come later. An outcome is known only when it happens. On July 1, 2016 "
         "some training bookings have no outcome yet, so we train only on bookings whose planned stay was already over: "
         "39,865 of 57,475. That choice depends on dates, not on the outcome, so canceled and completed bookings are "
         "treated alike. The chart shows it works: in every lead-time group the kept rows cancel at about the true rate, "
         "54% against 54% above 180 days. For validation and test we read labels on October 1, 2017, so no booking is "
         "dropped. Reading validation labels in January would have dropped 12,484 of 26,572 bookings.")

# ---------------------------------------------------------------- 7. Results
s = prs.slides.add_slide(BLANK)
header(s, 0, "Main result · 1 of 4", "The forest is better on the test window")
picture(s, FIG + "03_model_comparison.png", 0.6, 1.45, 8.0, 3.6)
card(s, 8.85, 1.5, 3.75, 3.5, MINT, None)
text(s, 9.07, 1.68, 3.4, 0.3, "TEST: RF MINUS LR", 14.5, TEAL, True)
text(s, 9.07, 2.08, 3.4, 0.3, "Log Loss", 15.5, GREY)
text(s, 9.07, 2.38, 3.4, 0.5, "-0.026", 30, NAVY, True)
text(s, 9.07, 2.92, 3.4, 0.3, "95% CI [-0.030, -0.021]", 14, INK)
text(s, 9.07, 3.42, 3.4, 0.3, "AUC", 15.5, GREY)
text(s, 9.07, 3.72, 3.4, 0.5, "+0.039", 30, NAVY, True)
text(s, 9.07, 4.26, 3.4, 0.3, "95% CI [+0.031, +0.050]", 14, INK)
box(s, 0.74, 5.2, 11.86, 0.6, "FFFFFF", LINE)
text(s, 0.95, 5.32, 11.5, 0.4, [[("Tuned on validation Log Loss:  ", {"bold": True, "color": NAVY}),
     ("LR  C = 0.1   ·   RF  100 trees, depth 20, min leaf 50   ·   same 39,865 bookings", {})]], 15.5, INK)
text(s, 0.76, 6.0, 11.8, 0.9, bullets([
    "Validation: LR and RF tie (0.6085 vs 0.6087). Test: RF 0.5724, LR 0.5980, baseline 0.6325.",
    "0.5 threshold catches only 6.8% (LR) and 10.0% (RF) of cancellations, so we compare Log Loss and AUC."]),
     15.5, spacing=3)
footer(s, "Intervals: bootstrap over whole booking weeks, 2,000 resamples, models held fixed. Validation scores are development scores; test scores are final.")
notes(s, "Main result 1 (about 1:15). We compare a constant baseline, logistic regression and a random forest, tuned on validation Log Loss. On validation, logistic regression and the forest tie "
         "in Log Loss, 0.6085 and 0.6087, against 0.6731 for the baseline. On the test window the forest is clearly "
         "better: Log Loss 0.5724 against 0.5980, and AUC 0.700 against 0.662. The week-block bootstrap intervals "
         "for those differences exclude zero: -0.0302 to -0.0214 in Log Loss and +0.0310 to +0.0497 in AUC. At the "
         "0.5 threshold both models flag few bookings, so we rely on Log Loss and AUC.")

# ---------------------------------------------------------------- 8. Importance
s = prs.slides.add_slide(BLANK)
header(s, 0, "Main result · 2 of 4", "Lead time carries most of the signal")
picture(s, FIG + "02_permutation_importance.png", 0.6, 1.4, 8.1, 3.15)
card(s, 8.9, 1.5, 3.7, 3.0, "FFFFFF")
text(s, 9.12, 1.66, 3.3, 0.3, "LR ODDS RATIOS", 14.5, TEAL, True)
ors = [("Lead time +72 days", "1.57"), ("Groups vs Online TA", "1.54"),
       ("Direct vs Online TA", "0.63"), ("Resort vs City", "0.50")]
for i, (lab, v) in enumerate(ors):
    y = 2.1 + i * 0.56
    text(s, 9.12, y, 2.5, 0.3, lab, 15, INK)
    text(s, 11.6, y, 0.8, 0.3, v, 17, CORAL if float(v) > 1 else TEAL, True, PP_ALIGN.RIGHT)
text(s, 0.76, 4.8, 11.8, 1.5, bullets([
    "Shuffling lead time raises validation Log Loss by 0.054 (LR) and 0.045 (RF), over twice any other column.",
    "Hotel and market segment come next.",
    "Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings with lower."]),
     16.5, spacing=4)
text(s, 0.78, 6.4, 11.8, 0.4, "These are associations, not causal effects.", 19.3, TEAL, True)
footer(s, "Permutation importance on the validation window, 5 shuffles per original column. Correlated columns can share importance; an odds ratio is not a probability multiplier.")
notes(s, "Main result 2 (about 0:50). We shuffled each original column five times on the "
         "validation window and measured the increase in Log Loss. Lead time is first in both models, 0.054 for "
         "logistic regression and 0.045 for the forest, more than twice any other column. Hotel and market segment "
         "follow. Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings "
         "go with lower odds. These are associations, not causal effects.")

# ---------------------------------------------------------------- 9. Calibration & subgroups
s = prs.slides.add_slide(BLANK)
header(s, 0, "Main result · 3 of 4", "Good ranking, imperfect probabilities")
picture(s, FIG + "05_subgroups.png", 0.6, 1.4, 8.3, 3.32)
items = [("Weak within lead-time bands", "RF AUC 0.61-0.66 per band; lead time alone: 0.646."),
         ("Probabilities run low", "Predicted 29-30% vs 32.6% observed; RF slope 1.33."),
         (">180 days is not ranked", "AUC 0.51; the archive cutoff leaves few such bookings.")]
for i, (h, b) in enumerate(items):
    y = 1.45 + i * 1.12
    card(s, 9.1, y, 3.5, 1.0, "FFFFFF")
    text(s, 9.28, y + 0.1, 3.2, 0.3, h, 13.5, NAVY, True)
    text(s, 9.28, y + 0.42, 3.2, 0.55, b, 12.5, GREY)
text(s, 0.76, 4.95, 11.8, 1.2, bullets([
    "RF beats the baseline in both hotels (AUC 0.75 resort, 0.67 city) and in every lead-time band.",
    "Errors change sign with lead time: LR predicts 19% for 0-7 days ahead, where 8% cancel."]), 16.5, spacing=4)
text(s, 0.78, 6.15, 11.8, 0.4, "RF is the better ranker; LR gives the more trustworthy probabilities (ECE 0.028 vs 0.047).",
     19.3, TEAL, True)
footer(s, "Run after the test was scored; descriptive only, nothing was changed because of them. Arrival month is not a valid subgroup here: it fixes lead time by construction.")
notes(s, "Main result 3 (about 1:00). These checks are descriptive and were run after the test was "
         "scored. The forest ranks better, but most of its ranking comes from separating short-lead from long-lead "
         "bookings. Both models under-predict the test rate by about three points, and the error flips sign with "
         "lead time. Bookings made more than 180 days ahead cannot be judged in this archive.")

# ---------------------------------------------------------------- 10. Claims
s = prs.slides.add_slide(BLANK)
header(s, 0, "Main result · 4 of 4", "What the evidence supports")
groups = [("SUPPORTED", TEAL, MINT, [
              "Both models beat the base rate on later bookings (RF -0.060 Log Loss)",
              "RF ranks later bookings better than LR (AUC +0.039)",
              "Lead time carries most of the signal"]),
          ("PARTLY", "B07A1E", "FBF3E2", [
              "Scores read as cancellation rates: about 3 points low, error varies with lead time",
              "Recalibrate first"]),
          ("NOT SUPPORTED / NOT TESTED", RED, BLUSH, [
              "0.5 threshold as an alert (recall ≤ 10%)",
              "Untouched holdout (scored at midterm)",
              "Performance at the moment of booking",
              "Causal effects; other hotels or years"])]
widths = [4.2, 3.35, 4.05]
x = 0.74
for (k, c, fill, its), w in zip(groups, widths):
    card(s, x, 1.55, w, 4.75, fill, None)
    text(s, x + 0.25, 1.75, w - 0.4, 0.35, k, 15, c, True)
    text(s, x + 0.25, 2.25, w - 0.45, 3.9, bullets(its), 15.5, INK, spacing=8)
    x += w + 0.12
footer(s, "Full claim-evidence table with intervals: final report, Section 6.")
notes(s, "Main result 4 (about 0:55). Walk the claim-evidence table quickly: three supported claims, one partly supported, four not supported "
         "or not tested. This is what drives the recommendation on the next slide.")

# ---------------------------------------------------------------- 11. Recommendation
s = prs.slides.add_slide(BLANK)
header(s, 0, "Implications · 1 of 2", "Hold: supported findings, not yet usable")
box(s, 0.74, 1.5, 2.6, 2.35, NAVY)
text(s, 0.74, 1.95, 2.6, 0.8, "HOLD", 40, "FFFFFF", True, PP_ALIGN.CENTER)
text(s, 0.9, 2.85, 2.3, 0.8, "not use, not reject", 15.5, "D6E4ED", align=PP_ALIGN.CENTER)
card(s, 3.5, 1.5, 9.1, 2.35, "FFFFFF")
text(s, 3.75, 1.66, 8.6, 0.3, "WHY NOT USE YET, IN ORDER OF WEIGHT", 14.5, TEAL, True)
text(s, 3.75, 2.05, 8.6, 1.8, [
    [("1  ", {"bold": True, "color": CORAL}), "Booking-time performance is untested: features were rebuilt near arrival."],
    [("2  ", {"bold": True, "color": CORAL}), "Probabilities are biased by lead time; misleading as rates (e.g. overbooking)."],
    [("3  ", {"bold": True, "color": CORAL}), "The final test is a second look at the midterm window."]], 16, INK, spacing=6)
card(s, 0.74, 4.05, 5.8, 2.4, MINT, None)
text(s, 0.98, 4.2, 5.4, 0.3, "PATH TO CONDITIONAL USE", 14.5, TEAL, True)
text(s, 0.98, 4.6, 5.4, 1.8, bullets([
    "Score prospectively on booking-time data for one season",
    "Recalibrate on recent bookings",
    "Set any alert threshold from real costs"]), 15.5, spacing=5)
card(s, 6.7, 4.05, 5.9, 2.4, BLUSH, None)
text(s, 6.93, 4.2, 5.5, 0.3, "DO NOT USE", 14.5, RED, True)
text(s, 6.93, 4.6, 5.55, 1.85, bullets([
    "At booking time, or as literal probabilities",
    "Beyond ~180 days lead time, or with the 0.5 cutoff",
    "For other hotels, periods or channel mixes",
    "For causal questions, or to refuse or charge guests"]), 15, spacing=3)
footer(s, "Not reject: the model beats the baseline in both hotels, every lead-time band and every booking month.")
notes(s, "Implications 1 (about 1:00). Our recommendation is hold. The findings are "
         "supported: the forest ranks later bookings better than logistic regression, and lead time carries most "
         "of the signal. But the features were recorded near arrival, the probabilities run about three points low, "
         "and this test window was already scored once at the Midterm, so the final test is a second look. Before "
         "anyone acts on these scores, the model needs a prospective test on booking-time data and recalibration. "
         "It should not be used for bookings made more than about 180 days ahead, as literal probabilities, or for "
         "causal or policy questions.")

# ---------------------------------------------------------------- I2. Learned + midterm
s = prs.slides.add_slide(BLANK)
header(s, 0, "Implications · 2 of 2", "What we learned, and what we improved")
card(s, 0.73, 1.5, 6.6, 4.95, "FFFFFF")
text(s, 0.98, 1.65, 6.2, 0.3, "IMPROVED SINCE THE MIDTERM", 14.5, TEAL, True)
rows = [("Data source", "Authors, year, journal and CSV origin stated up front"),
        ("Time split", "Split by booking date, so every score is on later bookings"),
        ("Key variable", "Lead time: over 2x the importance of any other column"),
        ("Labels and models", "Every validation booking scored; random forest added and tuned"),
        ("Test exposure", "Earlier scoring of the test window disclosed in every claim")]
for i, (a, b) in enumerate(rows):
    y = 2.08 + i * 0.86
    text(s, 0.98, y, 2.2, 0.75, a, 14, GREY, True)
    text(s, 3.1, y, 0.3, 0.4, "→", 16, CORAL, True)
    text(s, 3.45, y, 3.75, 0.75, b, 14, INK, True)
card(s, 7.5, 1.5, 5.1, 4.95, MINT, None)
text(s, 7.75, 1.65, 4.7, 0.3, "WHAT WE LEARNED", 14.5, TEAL, True)
text(s, 7.75, 2.1, 4.65, 4.3, [
    [("1  ", {"bold": True, "color": CORAL}), ("An outcome is known only when it happens.", {"bold": True, "color": NAVY})],
    [("Train on finished stays; read test labels after every outcome is in.", {"size": 14, "color": GREY})],
    [("2  ", {"bold": True, "color": CORAL}), ("A better ranker is not a better probability.", {"bold": True, "color": NAVY})],
    [("RF ranks best; LR is better calibrated.", {"size": 14, "color": GREY})],
    [("3  ", {"bold": True, "color": CORAL}), ("A test set is spent once it is seen.", {"bold": True, "color": NAVY})],
    [("Our final test is a second look, and we say so.", {"size": 14, "color": GREY})]], 16, INK, spacing=5)
footer(s, "Midterm deck: train 39,865 · validation 14,088 of 26,572 bookings · logistic regression only.")
notes(s, "Implications, part 2 (about 1:00). Since the midterm we state the data source up front; we split by booking "
         "date because the goal is predicting future bookings; we show which variable matters most, lead time; every "
         "validation booking is now scored and a random forest was added; and the earlier test scoring is disclosed. Then the three lessons: an outcome is known only "
         "when it happens, so labels must be read late enough; a better ranker is not a better probability; a test set is spent once seen.")

# ---------------------------------------------------------------- 13. Close
s = prs.slides.add_slide(BLANK)
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(DARK)
box(s, 0, 0, 0.16, 7.5, CORAL, shape=MSO_SHAPE.RECTANGLE)
text(s, 0.9, 1.55, 11.5, 0.5, "BOTTOM LINE", 14, "A9C6D4", True)
text(s, 0.88, 2.1, 11.8, 2.0, ["Lead time carries the signal; the forest",
                               "ranks later bookings best."], 38, "FFFFFF", True)
text(s, 0.9, 3.75, 11.4, 0.9,
     "Before anyone acts on the scores: test them on booking-time data and recalibrate.", 21, "D6E4ED")
text(s, 0.9, 5.6, 11, 0.5, "Thank you  •  Questions?", 26, GOLD, True)
text(s, 0.9, 6.5, 11.5, 0.4, "Report, code and tables: final/ in the project package", 13, "A9C6D4")
notes(s, "Close and open Q&A.")

# ---------------------------------------------------------------- 12. Contributions
s = prs.slides.add_slide(BLANK)
header(s, 0, "Backup · Team contributions", "Who did what, continued from the midterm")
text(s, 0.75, 1.5, 11.8, 0.5, "Both members took part in every stage and can explain the whole analysis.", 22, NAVY, True)
people = [("ZHE WANG", TEAL, MINT, "Emphasis: code and analysis", [
              "Final analysis pipeline: label rule, tuning, test scoring",
              "Bootstrap, calibration and subgroup checks",
              "Reproducibility: run_final.py, tests, verification"]),
          ("ZHENGXUAN DU", CORAL, BLUSH, "Emphasis: slides and talk", [
              "Slide design and story, carried over from the midterm deck",
              "Talk script and timing",
              "Figures and tables chosen for the talk"])]
for i, (name, c, fill, emph, its) in enumerate(people):
    x = 0.75 + i * 6.0
    card(s, x, 2.2, 5.75, 3.1, fill, None)
    text(s, x + 0.3, 2.42, 5.2, 0.35, name, 16.6, c, True)
    text(s, x + 0.3, 2.85, 5.2, 0.35, emph, 17, NAVY, True)
    text(s, x + 0.3, 3.35, 5.2, 1.9, bullets(its), 16, spacing=5)
card(s, 0.75, 5.5, 11.75, 0.85, "FFFFFF")
text(s, 1.0, 5.72, 11.3, 0.45,
     [[("Together:  ", {"bold": True, "color": TEAL}),
       ("final protocol, interpretation, claim-evidence table, recommendation, report and Q&A", {})]], 17, INK)
footer(s, "Same division as the midterm: both members in every stage, Zhe with more emphasis on code, Zhengxuan on slides.")
notes(s, "Keep this short (about 10 seconds), or skip it if time is tight. Check the bullets match what each of you "
         "actually did before presenting.")

prs.save(OUT)
print("saved", OUT, len(prs.slides._sldIdLst), "slides")
