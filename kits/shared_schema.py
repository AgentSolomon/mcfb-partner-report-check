"""Canonical schema shared by several kits: the partner agency roster."""
from common.importer import Field

AGENCIES = [
    Field("agency_id", aliases=["agency no", "agency number", "agency #", "agency code", "partner id", "site id", "agency nbr"], description="Unique agency/partner id"),
    Field("name", aliases=["agency name", "partner name", "site name", "organization"], description="Agency display name"),
    Field("city", required=False, default="", aliases=["town"], description="City"),
    Field("zip", required=False, default="", aliases=["zip code", "postal code", "zipcode"], description="ZIP code"),
    Field("lat", "float", required=False, aliases=["latitude", "y"], description="Latitude"),
    Field("lon", "float", required=False, aliases=["longitude", "lng", "long", "x"], description="Longitude"),
    Field("has_cold_storage", "bool", required=False, default=False, aliases=["cold storage", "cold storage (y/n)", "refrigeration", "has fridge", "refrigerated"], description="Can store refrigerated food"),
    Field("has_freezer", "bool", required=False, default=False, aliases=["freezer", "freezer (y/n)", "frozen storage"], description="Can store frozen food"),
    Field("households_monthly", "float", aliases=["hh served/mo", "households served", "households per month", "monthly households", "hh served"], description="Households served per month"),
    Field("weekly_capacity_lbs", "float", required=False, aliases=["weekly capacity lbs", "capacity lbs", "weekly capacity", "max lbs per week"], description="Pounds the agency can absorb per week"),
    Field("lbs_received_week", "float", required=False, default=0, aliases=["lbs received this week", "received this week", "week to date lbs", "wtd lbs"], description="Pounds already received this week"),
    Field("distribution_days", required=False, default="", aliases=["distribution days", "open days", "days open", "hours"], description="Days the agency distributes, e.g. Mon,Wed"),
    Field("last_report_date", "date", required=False, aliases=["last monthly report", "last report submitted", "report date", "last report"], description="Date the last monthly service report was submitted"),
    Field("status", required=False, default="Active", aliases=["agency status", "active"], description="Active / On Hold"),
]
