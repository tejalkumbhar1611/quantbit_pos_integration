import frappe
from frappe.utils import flt, nowdate
import requests
from requests.auth import HTTPBasicAuth

# --------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------
MENU_URL = "https://api.ipos247.com/v1/service/menu"
# USERNAME = "OptimusAPI"
# PASSWORD = "52061579230ac8de6b-3243-11f1-9"

# ---------------------------------------------------------
# FETCH MENU DATA
# ---------------------------------------------------------
def fetch_menu():

    settings = frappe.get_cached_doc("POS Integration Settings")

    payload = {
        "hotel_code": settings.hotel_code
    }

    res = requests.post(
        MENU_URL,
        json=payload,
        auth=HTTPBasicAuth(
            settings.username,
            settings.password
        ),
        timeout=120
    )

    res.raise_for_status()

    data = res.json()

    if data.get("status") != "success":
        frappe.throw(data.get("message"))

    return data.get("data", {}).get("items", [])


# ---------------------------------------------------------
# CREATE / UPDATE ITEM MASTER
# ---------------------------------------------------------
@frappe.whitelist()
def sync_menu_items():

    items = fetch_menu()

    created = updated = skipped = 0

    for row in items:

        try:

            # ----------------------------
            # SAFE ITEM KEY (IMPORTANT)
            # ----------------------------
            item_code = (row.get("item_name") or "").strip()

            if not item_code:
                skipped += 1
                continue

            unit_price = flt(row.get("unit_price") or 0)

            # ----------------------------
            # CHECK EXISTING ITEM
            # ----------------------------
            existing = frappe.db.get_value(
                "Item",
                {"item_code": item_code},
                "name"
            )

            if existing:

                # update price (optional)
                price_name = frappe.db.get_value(
                    "Item Price",
                    {"item_code": existing},
                    "name"
                )

                if price_name:
                    frappe.db.set_value(
                        "Item Price",
                        price_name,
                        "price_list_rate",
                        unit_price
                    )

                updated += 1
                continue

            # ----------------------------
            # CREATE ITEM
            # ----------------------------
            item = frappe.get_doc({
                "doctype": "Item",
                "item_code": item_code,
                "item_name": item_code,
                "item_group": "Products",
                "stock_uom": "Nos",
                "is_stock_item": 1,
                "description": row.get("description") or item_code,
                "custom_ipos_item_code": item_code,
                "gst_hsn_code":"999900"
            })

            item.flags.ignore_permissions = True
            item.insert()

            created += 1

        except Exception:
            frappe.log_error(frappe.get_traceback(), "MENU SYNC ERROR")

    return {
        "created": created,
        "updated": updated,
        "skipped": skipped
    }