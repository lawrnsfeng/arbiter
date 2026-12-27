# @usecases: notation coverage

Every notation element of UML 2.5.1 use case diagrams (ch. 18 UseCases, Annex B Table B.1 rows for use cases) and every
situation *UML Distilled* ch. 9 draws, with the corpus case that shows it.

| Element | UML 2.5.1 | Case |
|---|---|---|
| Actor as a stick figure, name below | §18.1.4, Fig. 18.2 | 01-library-lending |
| Actor as a classifier rectangle with «actor» | §18.1.4 | 02-shop-two-subjects, 03-checkout-extensions |
| Actor with a stereotype icon (custom image) | §18.1.4 | out of scope: needs images; the «actor» box carries the same meaning |
| Primary actors left, secondary (supporting) actors right | Distilled ch. 9 | 01-library-lending, 02-shop-two-subjects, 04-refund-approvals |
| Use case ellipse, name inside | §18.1.4, Fig. 18.1 | 01-library-lending |
| Use case name under the ellipse | §18.1.4 | out of scope: an alternative placement; inside reads best and keeps the ellipse compact |
| Long use case name wrapped inside the ellipse | §18.1.4 | 04-refund-approvals |
| Abstract use case (name in italic) | §9.2.4 | 01-library-lending, 04-refund-approvals, 05-stress-clinic |
| Extension points compartment in the ellipse | §18.1.4, Fig. 18.3 | 01-library-lending, 03-checkout-extensions |
| Use case as a classifier rectangle with the ellipse icon | §18.1.4, Fig. 18.11 | 02-shop-two-subjects |
| Extension points compartment of the rectangle form | §18.1.4, Fig. 18.11 | 02-shop-two-subjects |
| Subject (system boundary) with its name | §18.1.4, Fig. 18.1 | 01-library-lending |
| Subject with a keyword («subsystem», «component») | §18.1.4, Fig. 18.6 | 02-shop-two-subjects |
| Several subjects in one diagram | §18.1.3 | 02-shop-two-subjects |
| Use case outside any subject | §18.1.3 | 04-refund-approvals |
| Association between an actor and a use case | §18.1.3 | 01-library-lending |
| Multiplicities at both association ends | §18.1.3, Fig. 18.4 | 01-library-lending, 04-refund-approvals, 05-stress-clinic |
| Navigable association (arrowhead toward the actor it informs) | §11.5.4 | 01-library-lending, 02-shop-two-subjects, 04-refund-approvals |
| «include» (dashed, open head, base to included) | §18.1.4, Fig. 18.7 | 01-library-lending, 03-checkout-extensions, 05-stress-clinic |
| Chain of includes | §18.1.3 | 03-checkout-extensions |
| One use case included by several bases | §18.1.3 | 01-library-lending, 05-stress-clinic |
| «extend» (dashed, open head, extension to base) | §18.1.4, Fig. 18.3 | 01-library-lending, 03-checkout-extensions |
| Extend condition and extension point in a note on the extend | §18.1.4, Fig. 18.3 | 01-library-lending, 03-checkout-extensions, 05-stress-clinic |
| Extend with an extension point and no condition | §18.1.4 | 02-shop-two-subjects |
| Several extends into one base at different points | §18.1.3 | 03-checkout-extensions |
| Generalization between actors | §18.1.4, Fig. 18.5 | 01-library-lending |
| Actor hierarchy over several levels | §18.1.4 | 04-refund-approvals |
| Generalization between use cases | §18.1.4 | 01-library-lending, 04-refund-approvals, 05-stress-clinic |
| Note attached to a use case | §7.4.4 | 04-refund-approvals |
| Note attached to an actor | §7.4.4 | 02-shop-two-subjects |
| Note attached to a subject | §7.4.4 | 04-refund-approvals |
| A diagram near the size budgets | renderer budgets | 05-stress-clinic |
| Diagram frame with the `uc` heading | Annex A | out of scope: the figure caption names the diagram; a frame inside the figure repeats it |
| Use case owned by a classifier shown in its compartment | §18.1.4, Fig. 18.10 | out of scope: a class-diagram view; @class shows classifier compartments |
| Use case realized by a collaboration (dashed ellipse) | §11.7 | out of scope: composite structure notation, not a use case diagram |
| Association between two actors | §18.1.3 | out of scope: UML 2.5.1 forbids it; check() reports it |
| Use case text: scenarios, main and extension steps | Distilled ch. 9 | out of scope: textual; write it in prose or a table beside the diagram |
| Business use cases (slashed ellipse), use case levels | Distilled ch. 9 | out of scope: RUP and Cockburn conventions, not UML 2.5.1 notation |
