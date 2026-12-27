# How does a customer cancel an order while it is being processed?

An interruptible activity region (UML 2.5.1 §15.6.4, Fig. 15.68; Distilled ch. 11 "Interruptible Activity Regions") is a dashed rounded box around the actions a signal may cut short. An accept event action inside it, with no incoming flow, waits from the start for "Cancel order" (§16.10.4, Fig. 16.41); its interrupting edge (the zigzag) leaves the region and stops every token inside. A send signal action notifies the warehouse (§16.3.4, Fig. 16.18), and an accept time event action (the hourglass, Fig. 16.43) fires the monthly reminder outside the region.

@activity id=cancel title="Order processing that a cancel request interrupts"
| initial start |
| region work | | |
| action receive | Receive order | work |
| fork split | | work |
| action fill | Fill order | work |
| action invoice | Send invoice | work |
| send notify | Notify warehouse | work |
| action payment | Receive payment | work |
| join done | | work |
| accept cancel | Cancel order request | work |
| action cancelling | Cancel order |
| action close | Close order |
| merge m |
| final end |
| time month | end of month |
| action remind | Send reminder |
| flowfinal stop |
| start --> receive |
| receive --> split |
| split --> fill |
| split --> invoice |
| fill --> notify |
| invoice --> payment |
| notify --> done |
| payment --> done |
| done --> close |
| cancel ~~> cancelling |
| close --> m |
| cancelling --> m |
| m --> end |
| month --> remind |
| remind --> stop |
