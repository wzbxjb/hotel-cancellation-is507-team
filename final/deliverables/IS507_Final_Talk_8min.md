# Eight-minute talk outline

Matches the speaker notes in IS507_Final_Presentation.pptx. Target about 7:30 of speaking (450 seconds planned) plus about 0:30 spare for slide changes and hand-offs, so the 8-minute limit is safe. Split of the planned time: data and problem (slides 1 to 3) about 25%, main result (slides 4 to 7) about 50%, implications and what we learned (slides 8 to 10) about 25%; slides 11 to 13 (backups, contributions) are not timed.

## Data and problem (1:50)

### 0. Title (slide 1) (0:00-0:05, 5s)

Can earlier hotel bookings tell us which later bookings will be canceled? Group 16.

### 1. Question, data and target (slide 2) (0:05-1:00, 55s)

Can earlier hotel bookings tell us which later bookings will be canceled or become no-shows? A reservation is not an occupied room. We use the Hotel Booking Demand dataset, published by Antonio and colleagues in 2019: 119,390 anonymized booking records from two Portuguese hotels; one row is one booking. Cancellations and no-shows are the positive class. We score probabilities with Log Loss against a constant baseline. There is no booking-creation date, so we use arrival date minus lead time, and some fields were rebuilt near arrival. This is a retrospective analysis: prediction and association, not causes.

### 2. Split and label timing (slide 3) (1:00-1:50, 50s)

We split by booking date, on purpose: the model should predict bookings that come later. An outcome is known only when it happens, so on July 1, 2016 some training bookings have no outcome yet. We train only on bookings whose planned stay was already over: 39,865 of 57,475. That depends on dates, not outcomes, and the chart shows it works: in each lead-time group the kept rows cancel at about the true rate. Validation and test labels are read on October 1, 2017, so no booking is dropped. This is a retrospective evaluation.

## Main result (3:50)

### 3. Model comparison (slide 4) (1:50-3:05, 75s)

We compare a constant baseline, logistic regression and a random forest, all trained on the same 39,865 bookings and tuned on validation Log Loss. On validation, logistic regression and the forest tie in Log Loss, 0.6085 and 0.6087, against 0.6731 for the baseline. On the test window the forest is clearly better: Log Loss 0.5724 against 0.5980, and AUC 0.700 against 0.662. The week-block bootstrap intervals for those differences exclude zero: -0.0302 to -0.0214 in Log Loss and +0.0310 to +0.0497 in AUC. At the 0.5 threshold both models flag few bookings, so we rely on Log Loss and AUC.

### 4. Which variables matter (slide 5) (3:05-3:55, 50s)

We shuffled each original column five times on the validation window and measured the increase in Log Loss. Lead time is first in both models, 0.054 for logistic regression and 0.045 for the forest, more than twice any other column. Hotel and market segment follow. Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings go with lower odds. These are associations, not causal effects.

### 5. Calibration and subgroups (slide 6) (3:55-4:55, 60s)

Random forest looks like the winner, but are its probabilities accurate? On the left, the forest ranks bookings better, but within a lead-time group both models are weak, and beyond 180 days they cannot rank. On the right, both models make errors across lead-time groups. For bookings made within seven days of arrival, logistic regression predicts 19 percent and the forest 13 percent, while only 8 percent cancel. In most lead-time groups the forest is closer. Overall ECE, which groups bookings by predicted probability instead, is lower for logistic regression, 0.028 against 0.047. The two views differ, so neither model is consistently accurate. Better ranking is not accurate probabilities, and both need recalibration.

### 6. Claim-evidence table (slide 7) (4:55-5:40, 45s)

Walk the claim-evidence table quickly: three supported claims, one partly supported, four not supported or not tested. This is what drives the recommendation.

## Implications and what we learned (1:50)

### 7. Recommendation (slide 8) (5:40-6:35, 55s)

Our recommendation is hold. The findings are supported: the forest ranks later bookings better than logistic regression, and lead time carries most of the signal. But some features were recorded near arrival, so we cannot guarantee they were available when the booking was made. That is the key reason. Also the probabilities run about three points low, and this test window was already scored once before the design was finalized. Before anyone acts on the scores, they need a prospective test on booking-time data and recalibration. Do not use them beyond about 180 days of lead time, as literal probabilities, or for causal questions.

### 8. Lessons, and what we improved (slide 9) (6:35-7:20, 45s)

Three lessons: training rows must be chosen by date, not by outcome; better ranking is not accurate probabilities, and both models need recalibration; a test set is spent once seen. One-line recap of the orange tags on earlier slides: what we refined is that we state the source up front, split by booking date, score every validation booking, add and tune a random forest, and disclose that the test window had been seen.

### 9. Close (slide 10) (7:20-7:30, 10s)

One sentence: our result is a hold, a retrospective finding that is not yet ready for booking-time use. Thank you. Our code is on GitHub, and we are happy to take questions.
