"""Canonical columns for problem 4A, matching the builder pack (with aliases for real exports)."""
from common.importer import Field

N = "float"
REPORTS = [
    Field("report_id", aliases=["report id", "record id", "id"], description="Report ID"),
    Field("partner_id", aliases=["agency id", "agency #", "partner", "agency number"], description="Who reported"),
    Field("reporting_month", aliases=["month", "report month", "period"], description="YYYY-MM the report covers"),
    Field("report_kind", required=False, default="Pantry", aliases=["kind", "report type", "program"], description="Pantry, mobile market or school"),
    Field("date_of_distribution", "date", required=False, aliases=["distribution date", "market date"], description="Mobile markets: the market date"),
    Field("source", required=False, default="", aliases=["submitted via", "entry source"], description="Airtable form, staff-filled form, or Link2Feed export"),
    Field("submitted_on", "date", required=False, aliases=["submitted", "created", "date submitted", "created time"], description="Date entered"),
    Field("total_households", N, aliases=["households", "households served", "hh"], description="Households served"),
    Field("total_individuals", N, aliases=["individuals", "people served", "individuals served"], description="People served (visits)"),
    Field("age_0_17", N, required=False, aliases=["children", "0-17"], description="Ages 0-17"),
    Field("age_18_64", N, required=False, aliases=["adults", "18-64"], description="Ages 18-64"),
    Field("age_65_plus", N, required=False, aliases=["seniors", "65+"], description="65 and over"),
    Field("veterans", N, required=False, aliases=["veteran"], description="Veterans"),
    Field("eth_black", N, required=False, aliases=["black"], description="Ethnicity count"),
    Field("eth_hispanic", N, required=False, aliases=["hispanic"], description="Ethnicity count"),
    Field("eth_white", N, required=False, aliases=["white"], description="Ethnicity count"),
    Field("eth_asian", N, required=False, aliases=["asian"], description="Ethnicity count"),
    Field("eth_other", N, required=False, aliases=["other"], description="Ethnicity count"),
    Field("pct_food_from_mcfb", N, required=False, aliases=["% food from food bank", "pct food"], description="Share of the pantry's food from the food bank"),
    Field("meals_served", N, required=False, aliases=["meals"], description="Meal sites only"),
]
BY_ZIP = [
    Field("report_id", aliases=["report"], description="Report"),
    Field("zip", aliases=["zip code", "zipcode"], description="ZIP code"),
    Field("people", N, aliases=["individuals", "count"], description="People from that ZIP"),
]
EXPECTED = [
    Field("partner_id", aliases=["agency id"], description="Partner"),
    Field("report_kind", required=False, default="Pantry", description="Kind"),
    Field("reports_due", N, aliases=["due"], description="Reports owed"),
    Field("distributions_cancelled_nov", N, required=False, default=0, aliases=["cancelled"], description="Cancelled distributions"),
    Field("on_link2feed", "bool", required=False, default=False, aliases=["link2feed"], description="MCFB pulls numbers from Link2Feed"),
]
PARTNERS = [
    Field("partner_id", aliases=["agency id"], description="Partner"),
    Field("label", required=False, default="", aliases=["name"], description="Display name"),
    Field("type", required=False, default="", description="Partner type"),
    Field("families_per_week", N, required=False, aliases=["families"], description="Rough families a week"),
    Field("reports_monthly_by", required=False, default="", description="How it reports"),
]
VISITS = [
    Field("visit_id", required=False, default="", description="Visit"),
    Field("visit_date", "date", aliases=["date"], description="Date"),
    Field("person_key", required=False, default="", aliases=["client key", "person id"], description="Random stand-in for a person"),
    Field("partner_id", aliases=["agency id"], description="Where"),
    Field("home_zip", required=False, default="", aliases=["zip"], description="Home ZIP"),
    Field("household_size", N, required=False, default=1, description="People in the household that day"),
    Field("anonymous_visit", "bool", required=False, default=False, description="No person recorded"),
]
ANSWER_KEY = [
    Field("report_id", required=False, default="", description=""),
    Field("partner_id", description=""),
    Field("issue", description=""),
    Field("detail", required=False, default="", description=""),
]
ZIPS = [Field("zip", description="ZIP"), Field("town", required=False, default="", description="Town")]

SCHEMAS = {"reports": REPORTS, "by_zip": BY_ZIP, "expected": EXPECTED, "partners": PARTNERS,
           "visits": VISITS, "answer_key": ANSWER_KEY, "zips": ZIPS}
FILES = {"reports": "p4a_partner_reports_nov.csv", "by_zip": "p4a_partner_reports_nov_by_zip.csv",
         "expected": "p4a_expected_reports_nov.csv", "partners": "shared_partners.csv",
         "visits": "p4a_visits_deidentified.csv", "answer_key": "answer-keys/p4a_ANSWER_KEY_seeded_issues.csv",
         "zips": "shared_zip_codes.csv"}
