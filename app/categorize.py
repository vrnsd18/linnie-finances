"""Rule-based merchant -> (category, subcategory) classification.

Plain Python, no ML, no third-party service, per
`data/finances-tech-research/report.md` section 5: an ordered list of
`(pattern, category, subcategory)` rules, matched case-insensitively
against the merchant text, first-match-wins. Any merchant matching
nothing falls into an explicit "Uncategorized" bucket rather than being
silently swallowed into an existing category.

The parent/sub-category taxonomy (Dining Out, Living Expenses,
Discretionary, Transport, Medical / Coffee, Restaurant, Groceries,
Gas/Electrics, Entertainment, Gym, Subscriptions, ...) is the real one
documented in this task's prior research context rather than an invented
one. The exact parent -> sub-category grouping below (e.g. "Coffee" and
"Restaurant" under "Dining Out"; "Gas/Electrics" under "Living Expenses")
is this module's own reasonable default mapping - the source material
that named the taxonomy didn't spell out every parent/child pairing, so
treat these groupings as an editable starting point, not gospel.

This is deliberately a plain, hand-editable table: adding a merchant or a
whole new category is a one-line diff, no new infrastructure, no schema
migration. `RECATEGORIZE.md`-style bulk re-runs aren't needed at this data
volume - `app/cache.py`'s mtime-gated cache already re-parses (and
therefore re-categorizes) the whole file every time it changes on disk.
"""

from __future__ import annotations

import re

# (pattern, category, subcategory) - pattern is matched case-insensitively
# as a substring/regex search against the merchant text. Order matters:
# first match wins, so more specific rules are listed before broader ones
# within each category.
CATEGORY_RULES: list[tuple[str, str, str]] = [
    # --- Dining Out ---
    (r"starbucks|blue bottle|peet'?s|philz|coffee bean|dutch bros|caribou coffee|dunkin|\bcoffee\b",
     "Dining Out", "Coffee"),
    (r"doordash|uber eats|grubhub|postmates|seamless|caviar",
     "Dining Out", "Delivery"),
    (r"chipotle|sweetgreen|shake shack|mcdonald|chick-fil-a|panera|subway|domino|pizza|"
     r"taco bell|wendy|in-n-out|five guys|burger|deli|bistro|steakhouse|sushi|"
     r"restaurant|diner|\bcafe\b|\bgrill\b|kitchen|eatery",
     "Dining Out", "Restaurant"),

    # --- Living Expenses ---
    (r"trader joe|whole foods|safeway|kroger|costco|ralphs|h-e-b|aldi|sprouts|"
     r"publix|wegmans|vons|albertsons|grocery|supermarket",
     "Living Expenses", "Groceries"),
    (r"pg&e|\bpge\b|con ?edison|\bconed\b|national grid|duke energy|"
     r"electric company|electric utility|gas company|gas & electric|utility bill",
     "Living Expenses", "Gas/Electrics"),
    (r"comcast|xfinity|at&t|verizon|t-mobile|spectrum internet|"
     r"internet service|broadband",
     "Living Expenses", "Internet/Phone"),
    (r"\brent\b|landlord|property management|mortgage|\bhoa\b",
     "Living Expenses", "Housing"),
    (r"state farm|geico|allstate|progressive ins|liberty mutual|insurance",
     "Living Expenses", "Insurance"),

    # --- Discretionary ---
    (r"netflix|hulu|disney\+|max\.com|hbo max|spotify|apple\.com/bill|apple music|"
     r"paramount\+|peacock tv|youtube premium|nyt|new york times|audible",
     "Discretionary", "Subscriptions"),
    (r"amc theatres|regal cinemas|\bcinema\b|\bsteam\b|playstation|xbox|nintendo|"
     r"ticketmaster|stubhub|\bconcert\b|movie theater|bowling",
     "Discretionary", "Entertainment"),
    (r"equinox|planet fitness|\bla fitness\b|24 ?hour fitness|crossfit|"
     r"orangetheory|soulcycle|\bpeloton\b|\bgym\b|yoga studio",
     "Discretionary", "Gym"),
    (r"\bamazon\b|\btarget\b|best buy|\betsy\b|walmart|\bebay\b|nordstrom|macy's|"
     r"\bzara\b|\bh&m\b|ikea|home depot|lowe's",
     "Discretionary", "Shopping"),

    # --- Transport ---
    (r"\buber\b|\blyft\b|\btaxi\b|rideshare",
     "Transport", "Rideshare"),
    (r"\bshell\b|\bchevron\b|\bexxon\b|\bmobil\b|\barco\b|\bcostco gas\b|gas station|fuel stop",
     "Transport", "Gas"),
    (r"parking|parkwhiz|spothero|\bgarage\b",
     "Transport", "Parking"),
    (r"delta air|united airlines|southwest|american airlines|jetblue|"
     r"airbnb|marriott|hilton|\bhotel\b|\bairline\b|amtrak|\brental car\b",
     "Transport", "Travel"),

    # --- Medical ---
    (r"\bcvs\b|walgreens|rite aid|\bpharmacy\b",
     "Medical", "Pharmacy"),
    (r"kaiser|\bdentist\b|\bdental\b|optometry|\bvision\b|urgent care|\bclinic\b|"
     r"\bhospital\b|\bdoctor\b|physician",
     "Medical", "Doctor"),
]

DEFAULT_CATEGORY = "Uncategorized"
DEFAULT_SUBCATEGORY = "Uncategorized"

_COMPILED_RULES = [
    (re.compile(pattern, re.IGNORECASE), category, subcategory)
    for pattern, category, subcategory in CATEGORY_RULES
]

# All categories/subcategories the default rule set can produce, in the
# order they first appear - useful for building a stable filter-tag list
# even before any real data has been parsed.
ALL_CATEGORIES: list[str] = []
for _pattern, _category, _subcategory in CATEGORY_RULES:
    if _category not in ALL_CATEGORIES:
        ALL_CATEGORIES.append(_category)
ALL_CATEGORIES.append(DEFAULT_CATEGORY)


def categorize(merchant: str) -> tuple[str, str]:
    """Return (category, subcategory) for a merchant name.

    First-match-wins against the ordered rule table; falls back to the
    explicit ("Uncategorized", "Uncategorized") pair if nothing matches,
    so gaps in the rule table are visible in the dashboard rather than
    silently absorbed into an existing category.
    """
    text = merchant or ""
    for pattern, category, subcategory in _COMPILED_RULES:
        if pattern.search(text):
            return category, subcategory
    return DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY
