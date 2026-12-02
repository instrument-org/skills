---
name: amazon
description: "Find products, compare them, and work with the cart and orders on amazon.com, in the browser the user is signed in to."
metadata:
  hosts: "amazon.com"
---

# Amazon

## Searching

Search by opening the results address, `https://www.amazon.com/s?k=<words>`, words joined with `+`. Typing into Amazon's search box from an automated browser tends to bring up a verification page that only the user can pass, and the address gives the same results.

The orders search box does the same; search orders with `https://www.amazon.com/your-orders/search?search=<words>`.

## Orders

- A year's orders: `https://www.amazon.com/your-orders/orders?timeFilter=year-2025`.
- Buy again: `https://www.amazon.com/gp/buyagain`.
- Subscribe & Save subscriptions: `https://www.amazon.com/auto-deliveries`.
- A problem with an order or package (missing, damaged, late): `https://www.amazon.com/hz/pwo/?orderID=<order id>`.
- A return for an order: `https://www.amazon.com/spr/returns/cart?orderId=<order id>`, the page an order's "Return or replace items" opens.

## Whole Foods

Whole Foods delivery has its own storefront, `https://www.amazon.com/alm/storefront?almBrandId=VUZHIFdob2xlIEZvb2Rz`, and its own cart, `https://www.amazon.com/cart/localmarket?almBrandId=VUZHIFdob2xlIEZvb2Rz`. Items added there are in that cart only, not the main cart, and check out separately.
