# What does a library loan do while it sits in each state?

States show an internal behaviour compartment (UML 2.5.1 §14.2.4.4): entry, exit and do behaviours. Internal transitions carry guards, effects and a time event; `renew / defer` is a deferred event (§14.2.4.8.6). Also shown: a change event when(…), a completion transition from a do-activity into a choice, and a final state. UML Distilled ch. 10, internal activities and activity states.

@states id=library-loan title="A library loan and what each state does"
| initial i |
| state reserved | Reserved |
| reserved | entry / hold copy at desk |
| reserved | after(3 days) / remind member |
| reserved | exit / clear hold shelf |
| state on-loan | On loan |
| on-loan | entry / stamp due date |
| on-loan | renew [renewals < 3] / extend due |
| on-loan | reserve(member) / queue hold |
| on-loan | exit / log return |
| state overdue | Overdue |
| overdue | do / accrue fine daily |
| overdue | renew / defer |
| state searching | Searching shelves |
| searching | do / search for the copy |
| choice found |
| state lost | Lost |
| lost | entry / bill replacement |
| final returned |
| i --> reserved |
| reserved --> on-loan | collect(member) |
| on-loan --> overdue | when(today > due) |
| on-loan --> returned | return |
| overdue --> returned | return / charge fine |
| overdue --> searching | claims returned |
| searching --> found |
| found --> returned | [copy found] |
| found --> lost | [else] |
| lost --> returned | pay replacement |
