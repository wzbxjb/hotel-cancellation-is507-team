# Eight-minute talk outline

Matches the speaker notes in IS507_Final_Presentation.pptx. Course split: data and problem 25% (2:00), main result 50% (4:00), implications and what we learned 25% (2:00). 480 seconds planned; slides 1 and 10 to 13 (title, close, backups, contributions) are not timed.

## Data and problem (2:00)

### 1. Question, data and target (slide 2) (0:00-1:00, 60s)

Can earlier hotel bookings tell us which later bookings will be canceled or become no-shows? A reservation is not an occupied room. The data are 119,390 anonymized booking records from two Portuguese hotels, published by Antonio and colleagues in 2019; one row is one booking. Cancellations and no-shows are the positive class. We score probabilities with Log Loss against a constant baseline. There is no booking-creation date, so we use arrival date minus lead time, and some fields were rebuilt near arrival. This is a retrospective analysis: prediction and association, not causes.

### 2. Split and label timing (slide 3) (1:00-2:00, 60s)

We split by booking date: train, validation, test; tune on validation, score the test once. An outcome is known only when it happens. On July 1, 2016 some training bookings have no outcome yet, so we train only on bookings whose planned stay was already over: 39,865 of 57,475. That choice depends on dates, not on the outcome, so canceled and completed bookings are treated alike. If we kept bookings just because their outcome was already known, we would keep mostly early cancellations. Within each lead-time group the kept rows cancel at about the true rate. For validation and test we read labels on October 1, 2017, so no booking is dropped. Reading validation labels in January would have dropped 12,484 of 26,572 bookings.

## Main result (4:00)

### 3. Model comparison (slide 4) (2:00-3:15, 75s)

We compare a constant baseline, logistic regression and a random forest, all trained on the same 39,865 bookings and tuned on validation Log Loss. On validation, logistic regression and the forest tie in Log Loss, 0.6085 and 0.6087, against 0.6731 for the baseline. On the test window the forest is clearly better: Log Loss 0.5724 against 0.5980, and AUC 0.700 against 0.662. The week-block bootstrap intervals for those differences exclude zero: -0.0302 to -0.0214 in Log Loss and +0.0310 to +0.0497 in AUC. At the 0.5 threshold both models flag few bookings, so we rely on Log Loss and AUC.

### 4. Which variables matter (slide 5) (3:15-4:05, 50s)

We shuffled each original column five times on the validation window and measured the increase in Log Loss. Lead time is first in both models, 0.054 for logistic regression and 0.045 for the forest, more than twice any other column. Hotel and market segment follow. Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings go with lower odds. These are associations, not causal effects.

### 5. Calibration and subgroups (slide 6) (4:05-5:05, 60s)

These checks are descriptive and were run after the test was scored. The forest ranks better, but most of its ranking comes from separating short-lead from long-lead bookings. Both models under-predict the test rate by about three points (29.4% and 30.0% predicted against 32.6% observed), and the error flips sign with lead time. Bookings made more than 180 days ahead cannot be judged in this archive.

### 6. Claim-evidence table (slide 7) (5:05-6:00, 55s)

Walk the claim-evidence table quickly: three supported claims, one partly supported, four not supported or not tested. This is what drives the recommendation.

## Implications and what we learned (2:00)

### 7. Recommendation (slide 8) (6:00-7:00, 60s)

Our recommendation is hold. The findings are supported: the forest ranks later bookings better than logistic regression, and lead time carries most of the signal. But the features were recorded near arrival, the probabilities run about three points low, and this test window was already scored once at the Midterm, so the final test is a second look. Before anyone acts on these scores, the model needs a prospective test on booking-time data and recalibration. It should not be used for bookings made more than about 180 days ahead, as literal probabilities, or for causal or policy questions.

### 8. Lessons, and what we improved (slide 9) (7:00-8:00, 60s)

Three lessons: training rows must be chosen by date, not by outcome; a better ranker is not a better probability; a test set is spent once seen. One-line recap of the orange tags on earlier slides: since the midterm we state the source up front, split by booking date, score every validation booking, add and tune a random forest, and disclose that the test window had been seen.
