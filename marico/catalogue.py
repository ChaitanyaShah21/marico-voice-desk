"""Load the supplied workbook into typed, keyed records."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from hashlib import file_digest
from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import load_workbook


IST = ZoneInfo("Asia/Kolkata")
LANGUAGES = {"English": "en-IN", "Hindi": "hi-IN", "Tamil": "ta-IN"}


def paise(value):
    amount = Decimal(str(value)) * 100
    if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value():
        raise ValueError(f"Invalid workbook price: {value}")
    return int(amount)


def rupees(amount_paise):
    whole, remainder = divmod(amount_paise, 100)
    return whole if remainder == 0 else amount_paise / 100


@dataclass(frozen=True)
class Product:
    sku: str
    brand: str
    name: str
    pack: str
    category: str
    mrp: int
    price: int
    unit: str
    minimum: int

    @property
    def label(self):
        return f"{self.name} {self.pack}"

    def line(self, quantity):
        return {
            "sku": self.sku,
            "name": self.name,
            "pack_size": self.pack,
            "selling_unit": self.unit,
            "quantity": quantity,
            "unit_billing_price_inr": rupees(self.price),
            "line_value_inr": rupees(self.price * quantity),
        }


@dataclass(frozen=True)
class Retailer:
    id: str
    name: str
    city: str
    state: str
    distributor: str
    contact: str
    language: str
    window_start: time
    window_end: time
    cadence_days: int
    brands: tuple
    opportunity: str
    suppressed: bool

    @property
    def locale(self):
        return LANGUAGES.get(self.language, "en-IN")

    @property
    def window_label(self):
        return f"{self.window_start:%H:%M}–{self.window_end:%H:%M}"


@dataclass(frozen=True)
class Purchase:
    sku: str
    ordered_on: date
    last_quantity: int
    previous_quantity: int
    monthly_quantity: int


@dataclass(frozen=True)
class Inventory:
    units: int
    updated: date


def as_date(value):
    return value.date() if isinstance(value, datetime) else date.fromisoformat(str(value))


def sheet_rows(workbook, name):
    rows = iter(workbook[name].values)
    headers = next(rows)
    for row in rows:
        if any(value is not None for value in row):
            yield dict(zip(headers, row))


def indexed(rows, key):
    result = {}
    for row in rows:
        value = key(row)
        if value in result:
            raise ValueError(f"Duplicate workbook key: {value}")
        result[value] = row
    return result


def count(value, field, *, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer ≥ {minimum}: {value}")
    return value


class Catalogue:
    def __init__(self, workbook_path: Path):
        self.products = {}
        self.retailers = {}
        self.contacts = {}
        self.inventory = {}
        self.history = defaultdict(dict)
        with Path(workbook_path).open("rb") as source:
            self.fingerprint = file_digest(source, "sha256").hexdigest()
            source.seek(0)
            workbook = load_workbook(source, read_only=True, data_only=True)
            try:
                self._load(workbook)
            finally:
                workbook.close()

    def _load(self, workbook):
        products = indexed(sheet_rows(workbook, "Product_Master"), lambda row: row["SKU_ID"])
        for sku, row in products.items():
            self.products[sku] = Product(
                sku, row["Brand"], row["Product_Name"], row["Pack_Size"],
                row["Category"], paise(row["MRP_INR"]),
                paise(row["Distributor_Billing_Price_INR"]), row["Selling_Unit"],
                count(row["MOQ_Units"], "Minimum order quantity", minimum=1),
            )

        retailers = indexed(sheet_rows(workbook, "Retailer_Master"), lambda row: row["Retailer_ID"])
        preferences = indexed(sheet_rows(workbook, "Retailer_Preferences"), lambda row: row["Retailer_ID"])
        if retailers.keys() != preferences.keys():
            raise ValueError("Retailer and preference sheets contain different retailer IDs")
        for retailer_id, row in retailers.items():
            pref = preferences[retailer_id]
            open_at, close_at = (time.fromisoformat(part.strip()) for part in pref["Preferred_Calling_Window"].split("-"))
            if close_at <= open_at:
                raise ValueError(f"Invalid calling window for {retailer_id}")
            if pref["Preferred_Language"] != row["Preferred_Language"]:
                raise ValueError(f"Conflicting language preferences for {retailer_id}")
            if pref["Do_Not_Call_Flag"] not in {"Yes", "No"}:
                raise ValueError(f"Unknown opt-out status for {retailer_id}")
            self.retailers[retailer_id] = Retailer(
                retailer_id, row["Retailer_Name"], row["City"], row["State"],
                row["Distributor_ID"], row["Synthetic_Contact_ID"], pref["Preferred_Language"],
                open_at, close_at, count(pref["Purchase_Frequency_Days"], "Cadence", minimum=1),
                tuple(brand.strip() for brand in pref["Preferred_Brands"].split(",")),
                pref["Cross_Sell_Opportunity"], pref["Do_Not_Call_Flag"] == "Yes",
            )
        self.contacts = indexed(self.retailers.values(), lambda retailer: retailer.contact)

        balances = indexed(
            sheet_rows(workbook, "Distributor_Inventory"),
            lambda row: (row["Distributor_ID"], row["SKU_ID"]),
        )
        distributors = {retailer.distributor for retailer in self.retailers.values()}
        for (distributor, sku), row in balances.items():
            if distributor not in distributors or sku not in self.products:
                raise ValueError(f"Unknown distributor or product in inventory: {distributor}/{sku}")
            self.inventory[distributor, sku] = Inventory(
                count(row["Available_Stock_Units"], "Available stock"), as_date(row["Last_Updated"]),
            )
        expected = {(distributor, sku) for distributor in distributors for sku in self.products}
        if self.inventory.keys() != expected:
            raise ValueError("Missing distributor/SKU stock rows")
        self.snapshot = max(stock.updated for stock in self.inventory.values())

        history = indexed(
            sheet_rows(workbook, "Purchase_History"),
            lambda row: (row["Retailer_ID"], row["SKU_ID"]),
        )
        for (retailer_id, sku), row in history.items():
            if retailer_id not in self.retailers or sku not in self.products:
                raise ValueError(f"Unknown retailer or product in history: {retailer_id}/{sku}")
            ordered_on = as_date(row["Order_Date"])
            age = count(row["Days_Since_Last_Order"], "Days since last order")
            if (self.snapshot - ordered_on).days != age:
                raise ValueError(f"History age does not match snapshot for {retailer_id}/{sku}")
            self.history[retailer_id][sku] = Purchase(
                sku, ordered_on, count(row["Last_Order_Quantity_Units"], "Last order quantity"),
                count(row["Previous_Order_Quantity_Units"], "Previous order quantity"),
                count(row["Average_Monthly_Quantity_Units"], "Average monthly quantity"),
            )
        self.scenarios = tuple(sheet_rows(workbook, "Call_Scenarios"))

    def reorder_candidates(self, retailer, available, day, purchases):
        def rank(purchase):
            age = max(0, (day - purchase.ordered_on).days)
            product = self.products[purchase.sku]
            return (-age, product.brand not in retailer.brands, purchase.sku)

        return sorted(
            (purchase for purchase in purchases.values()
             if available.get(purchase.sku, 0) >= self.products[purchase.sku].minimum),
            key=rank,
        )

    def popular(self, distributor, available, *, keep=lambda product: True, limit=3):
        """Rank in-stock products by monthly purchase value across shops served by the same distributor."""
        def ranking(retailers):
            value, shops = defaultdict(int), defaultdict(int)
            for retailer in retailers:
                for sku, purchase in self.history[retailer.id].items():
                    value[sku] += purchase.monthly_quantity * self.products[sku].price
                    shops[sku] += 1
            return value, shops

        peers = [retailer for retailer in self.retailers.values() if retailer.distributor == distributor]
        value, shops = ranking(peers)
        if len(value) < limit:
            value, shops = ranking(self.retailers.values())
        ranked = sorted(value, key=lambda sku: (-value[sku], -shops[sku], sku))
        chosen, names = [], set()
        for sku in ranked:
            product = self.products[sku]
            if available.get(sku, 0) >= product.minimum and keep(product) and product.name not in names:
                chosen.append(product)
                names.add(product.name)
            if len(chosen) == limit:
                break
        return chosen

    def companion(self, retailer, basket, available, purchases, day):
        hint = retailer.opportunity.lower()
        choices = [
            product for product in self.products.values()
            if product.sku not in basket and product.sku not in purchases
            and available.get(product.sku, 0) >= product.minimum
        ]
        if "personal care" in hint:
            choices = [p for p in choices if p.brand in {"Livon", "Set Wet"}]
        elif "oats" in hint:
            choices = [p for p in choices if "oats" in p.name.lower()]
        elif "gold replenishment" in hint:
            refills = [
                purchase for purchase in self.reorder_candidates(retailer, available, day, purchases)
                if purchase.sku in {"P006", "P007"} and purchase.sku not in basket
                and (day - purchase.ordered_on).days >= retailer.cadence_days
            ]
            if refills:
                return self.products[refills[0].sku], "replenishment"
            return None, None
        else:
            return None, None
        return min(choices, key=lambda p: (p.price, p.sku), default=None), "trial"
