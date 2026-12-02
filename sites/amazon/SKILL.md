---
name: amazon
description: "Find products, compare them, and work with the cart and orders on amazon.com, in the browser the user is signed in to."
metadata:
  hosts: "amazon.com"
---

# Amazon

Amazon's pages are long and change often; go by addresses where you can, and read a page's snapshot for what it shows.

## Searching

Search by opening the results address, `https://www.amazon.com/s?k=<words>`, words joined with `+`. Typing into Amazon's search box from an automated browser tends to bring up a verification page that only the user can pass, and the address gives the same results.

- Sort with `&s=`: `price-asc-rank`, `price-desc-rank`, `review-rank`, `date-desc-rank`.
- More results: `&page=2`, and so on.
- Sponsored results are mixed in and marked "Sponsored"; say so when you suggest one.

## Products

- A product's page is `https://www.amazon.com/dp/<ASIN>`. The ASIN is the 10-character id after `/dp/` in a result's link; open that short address rather than the long one with tracking.
- The price, the delivery date and whether it ships to the user's address depend on the size or color picked and on the user being signed in; check them on the product page, not in the results.
- Ratings, the "Customers say" summary and the question answers are on the product page; reviews are at `https://www.amazon.com/product-reviews/<ASIN>`.

## Cart and orders

- Cart: `https://www.amazon.com/gp/cart/view.html`.
- Orders: `https://www.amazon.com/gp/css/order-history`; search them with `https://www.amazon.com/your-orders/search?search=<words>`.
- Buy again: `https://www.amazon.com/gp/buyagain`.
- Checkout's last button ("Place your order") charges the user. Stop before it and confirm the items, the total and the address with them.

## Signed out

A page that asks for a sign-in is the user's to answer: hand them the tab rather than typing a password.
