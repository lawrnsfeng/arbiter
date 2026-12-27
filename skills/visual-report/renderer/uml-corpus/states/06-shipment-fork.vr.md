# How does a shipment prepare three things at once and continue when all three are done?

An orthogonal composite has three regions, each with an initial pseudostate and its own final state (UML 2.5.1 §14.2.4.3, §14.2.4.5). A fork enters chosen substates of every region at once, bypassing the initials (§14.2.4.6). The composite's completion transition fires when all regions reach their final states. A group transition leaves the composite from its border. UML Distilled ch. 10, concurrent states.

@states id=shipment title="A shipment prepares labels, packing and customs at once"
| initial i |
| state booked | Booked |
| fork split |
| state preparing | Preparing |
| region labels | labelling | preparing |
| initial l0 | | labels |
| state printing | Printing label | labels |
| final l1 | | labels |
| region pack | packing | preparing |
| initial p0 | | pack |
| state boxing | Boxing | pack |
| final p1 | | pack |
| region customs | customs | preparing |
| initial c0 | | customs |
| state declaring | Declaring goods | customs |
| final c1 | | customs |
| state ready | Ready to ship |
| final shipped |
| i --> booked |
| booked --> preparing | standard |
| booked --> split | express |
| split --> printing |
| split --> boxing |
| split --> declaring |
| l0 --> printing |
| printing --> l1 | printed |
| p0 --> boxing |
| boxing --> p1 | taped |
| c0 --> declaring |
| declaring --> c1 | cleared |
| preparing --> ready |
| preparing --> booked | address changed |
| ready --> shipped | collected |
