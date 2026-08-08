from app.categorize import ALL_CATEGORIES, DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY, categorize


def test_known_merchants_map_to_expected_category_and_subcategory():
    cases = [
        ("Blue Bottle Coffee", "Dining Out", "Coffee"),
        ("Starbucks", "Dining Out", "Coffee"),
        ("Chipotle", "Dining Out", "Restaurant"),
        ("DoorDash", "Dining Out", "Delivery"),
        ("Whole Foods Market", "Living Expenses", "Groceries"),
        ("Trader Joe's", "Living Expenses", "Groceries"),
        ("PG&E", "Living Expenses", "Gas/Electrics"),
        ("Comcast Xfinity", "Living Expenses", "Internet/Phone"),
        ("Netflix", "Discretionary", "Subscriptions"),
        ("AMC Theatres", "Discretionary", "Entertainment"),
        ("Equinox", "Discretionary", "Gym"),
        ("Amazon", "Discretionary", "Shopping"),
        ("Uber", "Transport", "Rideshare"),
        ("Shell", "Transport", "Gas"),
        ("Delta Air Lines", "Transport", "Travel"),
        ("CVS Pharmacy", "Medical", "Pharmacy"),
        ("Kaiser Permanente", "Medical", "Doctor"),
    ]
    for merchant, expected_category, expected_subcategory in cases:
        category, subcategory = categorize(merchant)
        assert (category, subcategory) == (expected_category, expected_subcategory), merchant


def test_matching_is_case_insensitive():
    assert categorize("STARBUCKS #4213") == ("Dining Out", "Coffee")
    assert categorize("starbucks downtown") == ("Dining Out", "Coffee")


def test_unknown_merchant_falls_back_to_uncategorized():
    assert categorize("Gadget Shack") == (DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY)


def test_empty_or_missing_merchant_falls_back_to_uncategorized():
    assert categorize("") == (DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY)
    assert categorize(None) == (DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY)


def test_first_match_wins_for_ambiguous_text():
    # "Starbucks Reserve Roastery" contains both a coffee-shop name and
    # (incidentally) other words - the earlier, more specific Coffee rule
    # should win over any later, broader Restaurant rule.
    assert categorize("Starbucks Reserve Roastery") == ("Dining Out", "Coffee")


def test_all_categories_includes_uncategorized_fallback():
    assert DEFAULT_CATEGORY in ALL_CATEGORIES
    assert len(ALL_CATEGORIES) == len(set(ALL_CATEGORIES))  # no duplicates
