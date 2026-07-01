import frappe
import requests

def post_data_to_pos():

    settings = frappe.get_single("POS Integration Settings")
    base_url = settings.url
    user = frappe.get_doc("User", frappe.session.user)

    api_key = user.api_key
    api_secret = user.get_password("api_secret")

    # frappe.log_error(f"API Key: {api_key}, API Secret: {api_secret}, Base URL: {base_url}, User: {frappe.session.user}")

    if not api_key or not api_secret:
        frappe.throw(
            f"API Key/Secret is not configured for user '{frappe.session.user}'."
        )

    url1 = (
        f"{base_url}/api/method/"
        "quantbit_pos_integration.quantbit_pos_integration.pos_integration.pos_item_create.sync_menu_items"
    )

    url2 = (
        f"{base_url}/api/method/"
        "quantbit_pos_integration.quantbit_pos_integration.pos_integration.pos_sales_invoice.sync_sales"
    )

    payload = {
        "hotel_code": settings.hotel_code
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"token {api_key}:{api_secret}"
    }


    response1 = requests.post(url1, json=payload, headers=headers)
    response2 = requests.post(url2, json=payload, headers=headers)

    if response1.status_code != 200:
        frappe.log_error(f"Failed to post menu items: {response1.text}")

    if response2.status_code != 200:
        frappe.log_error(f"Failed to post sales data: {response2.text}")
