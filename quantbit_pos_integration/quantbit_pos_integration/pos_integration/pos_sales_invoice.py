import frappe
from frappe.utils import flt, nowdate, today
import requests
from requests.auth import HTTPBasicAuth


# --------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------
SALES_URL = "https://api.ipos247.com/v1/fas/get_sales_data"
USERNAME = "OptimusAPI"
PASSWORD = "52061579230ac8de6b-3243-11f1-9"


# --------------------------------------------------------------------
# FETCH SALES.
# --------------------------------------------------------------------
def fetch_sales(from_date, to_date):
    settings = frappe.get_cached_doc("POS Integration Settings")
    payload = {
        "hotel_code": settings.hotel_code,
        "fromdate": from_date,
        "todate": to_date
    }

    res = requests.post(
        SALES_URL,
        json=payload,
        auth=HTTPBasicAuth(settings.username, settings.password),
        timeout=120
    )

    res.raise_for_status()

    data = res.json()

    if data.get("status") != "success":
        frappe.throw(data.get("message"))

    return data.get("data", [])


# --------------------------------------------------------------------
# SYNC SALES
# --------------------------------------------------------------------
@frappe.whitelist()
def sync_sales(from_date=None, to_date=None):
    from_date = from_date or nowdate()
    to_date = to_date or nowdate()

    sales = fetch_sales(from_date, to_date)

    created = failed = skipped = 0
    errors = []

    for sale in sales:

        try:

            if frappe.db.exists("Sales Invoice", {
                "custom_ipos_record_id": sale.get("record_id"),
                "docstatus": 1
            }):
                skipped += 1
                continue

            create_sales_invoice(sale)

            created += 1

        except Exception:
            failed += 1

            errors.append({
                "record_id": sale.get("record_id"),
                "error": frappe.get_traceback()
            })

            frappe.log_error(frappe.get_traceback(), "iPOS SYNC ERROR")

    return {
        "created": created,
        "failed": failed,
        "skipped": skipped,
        "errors": errors
    }


# --------------------------------------------------------------------
# CREATE SALES INVOICE
# --------------------------------------------------------------------
def create_sales_invoice(sale):

    settings = frappe.get_cached_doc("POS Integration Settings")

    si = frappe.new_doc("Sales Invoice")

    si.customer = settings.default_walk_in_customer
    si.posting_date = sale.get("record_date") or frappe.utils.nowdate()

    # -------------------------
    # ACCOUNTING ONLY MODE
    # -------------------------
    si.is_pos = 1
    si.update_stock = 0   # IMPORTANT FIX

    si.custom_ipos_record_id = sale.get("record_id")

    total = 0

    for row in sale.get("details", []):

        # -------------------------
        # ITEM NAME (POS)
        # -------------------------
        item_name = (row.get("item_name") or row.get("charge_name") or "").strip()

        if not item_name:
            frappe.log_error(str(row), "Missing item name")
            continue

        # -------------------------
        # DO NOT REQUIRE ITEM MASTER
        # -------------------------
        # We use a single generic item OR auto item
       

        qty = flt(row.get("quantity") or 1)
        amount = flt(row.get("amount") or 0)

        rate = amount / qty if qty else amount

        si.append("items", {
            "item_code": item_name,   # SINGLE SERVICE ITEM
            "qty": qty,
            "rate": rate,
            "description": item_name
        })

        total += amount

    if not si.items:
        frappe.log_error(str(sale), "EMPTY ACCOUNTING INVOICE")
        return None

    # -------------------------
    # PAYMENT
    # -------------------------
    si.append("payments", {
        "mode_of_payment": "Cash",
        "amount": flt(sale.get("amount_paid") or total)
    })

    si.flags.ignore_permissions = True
    si.insert()
    si.submit()

    return si

# --------------------------------------------------------------------
# MANUAL SYNC (ONLY ONE FUNCTION)
# --------------------------------------------------------------------
SYNC_DATE = today()  

@frappe.whitelist()
def sync_today():
    return sync_sales(SYNC_DATE, SYNC_DATE)