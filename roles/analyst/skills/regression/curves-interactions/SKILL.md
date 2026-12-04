---
name: regression-curves-interactions
description: Effects that bend or depend on each other. Quadratic terms and the peak, interaction terms, and transforming y.
---

Use this when more of x stops helping (diminishing returns, a best dose, a best posting frequency), or when one driver's effect depends on another's level.

- Curve in the scatter or in the residuals: add a squared term, `y ~ x + I(x**2)`. A negative squared coefficient means the effect flattens and then turns down.
- The curve peaks at x = −b1 / (2 × b2). Report the peak only if it lies inside the observed x range, and give its interval by bootstrap. A peak outside the data is an extrapolation.
- Center x before squaring when x sits far from zero. The fit is the same and the two coefficients stop overlapping.
- Interaction: `y ~ x1 * x2` fits x1, x2 and their product. The product's coefficient is how much x1's slope changes per unit of x2. A negative one means the two drivers substitute for each other; a positive one means they reinforce each other.
- With an interaction in the model, the coefficient on x1 alone is its slope when x2 = 0. Report x1's slope at two or three named levels of x2 instead of that single number.
- Keep the lower-order terms. A model with x² keeps x; a model with x1·x2 keeps x1 and x2, whatever their p-values.
- Residual spread that grows with the fitted value: transform y. Try the square root, the fourth root and the log, refit each, and keep the one whose residual plot is a level band. Forecasts and intervals then come back through the inverse transform.
- With log y, a slope b means each unit of x multiplies y by e^b. Report it as a percent change.
- Each added curve or interaction is a choice among model versions. Count how many you tried and confirm the winner on held-out data, as the parent skill says.

Worked cases (ISYE 4031, numbers as printed in the lectures):
- Example 4.11, Gasoline Mileage: mileage = 25.72 + 4.98 × units − 1.02 × units², where units is the amount of additive. Mileage peaks at 2.44 units.
- Example 4.13, Bonner Frozen Foods, 25 regions: sales = −2.35 + 2.36 × RadioTV + 4.18 × Print − 0.349 × RadioTV × Print, interaction p = 0.00002. Each ad channel's return shrinks as spend on the other grows. At RadioTV = 2 and Print = 5 the estimate is 19.80, interval for the average [19.25, 20.35].
- Example 4.12, Fresh detergent: demand against price difference plus advertising and advertising squared (17.32 + 1.31 × PriceDif − 3.70 × AdvExp + 0.349 × AdvExp²). The squared term is positive, so each added unit of advertising returns more than the last once spend passes 3.70 / (2 × 0.349) = 5.3.

The same shapes answer: where does posting frequency stop paying, does paid reach add to organic reach or replace it, does a discount work better with or without an email push.

Report: the fitted curve or the slope of x1 at named levels of x2, the peak with its interval when one exists inside the data, and the versions tried.
