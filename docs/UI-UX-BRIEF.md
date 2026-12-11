# UI/UX Brief
## Direction
Polished editorial apparel storefront with coherent typography, restrained motion and usable customer-care paths. Functional storefront scope is limited; do not imply that checkout/payment works.

## Routes
- / — storefront and help entry.
- /help — order lookup and complaint flow.
- /track — ticket plus order number status lookup.
- /support/login — support authentication.
- /support — authenticated ticket queue and detail/update view.

## Customer storefront
Use strong product photography, collection areas and responsive navigation. Search/help/cart may provide realistic affordances; cart is local/visual. Keep Help easy to find.

## Complaint portal
Step 1 order number with example, lookup, clear invalid-order feedback. On success show customer and item snapshot. Step 2 choose text or voice; provide recording/upload state, constraints and accessible controls. Show readable stages: verifying order, transcribing (voice), analyzing, creating ticket. On success show ticket number, summary and status plus status-view link. Never ask customer to approve AI output. Preserve typed text on recoverable errors.

## Support console
Separate login from customer storefront interaction. Desktop-first queue/detail layout with responsive tablet behavior. Queue shows ticket/order number, customer, summary, priority, status, source and age. Detail emphasizes summary and English complaint; original input, order items, review reason and chronological history remain accessible. Status/assignment controls need explicit labels and success/errors. Priority and review flags cannot rely on color alone.

## Accessibility and motion
Keyboard support, semantic labels, visible focus, readable font sizes, contrast, large touch targets, reduced-motion support, restrained smooth hover transitions. Explain waiting states instead of indefinite spinner. Avoid horizontal overflow.

## PWA
Offer install when supported and instructions otherwise. Cache shell/fallback assets only. Complaint submit and status lookup require network; never display success until backend confirms ticket creation.
