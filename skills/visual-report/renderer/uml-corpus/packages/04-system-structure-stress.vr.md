# How is a marketplace split into packages, from model to deployable modules?

A stress case near the budget (UML 2.5.1 ch. 12 together): a «model» package nesting three levels deep, packages drawn with their contents beside name-only packages, classifiers of several kinds (class, abstract class, interface, enumeration) inside packages with their visibility, a package URI property {uri=…} (§12.2.4), a package import and an element import (pricing imports the single class Listing, §12.2.4 ElementImport) and a «merge» crossing nesting levels, a realization across package borders and a note on a package. UML Distilled ch. 7 (Packages, Packages and Dependencies, Package Aspects, Implementing Packages: the interface in one package and its implementation in another).

@packages id=market title="Marketplace: packages and the interfaces between them"
| package market | Marketplace | | model, {uri=https://market.example/model} |
| package selling | Selling | market |
| package listings | Listings | selling |
| class listing | + Listing | listings |
| enum state | + ListingState | listings |
| package pricing | Pricing | selling |
| abstract rule | + PriceRule | pricing |
| class promo | - PromoRule | pricing |
| package buying | Buying | market |
| class cart | + Cart | buying |
| interface gateway | + PaymentGateway | buying |
| package infra | Infrastructure |
| class stripe | + StripeGateway | infra |
| package util | Utilities |
| package pricing-v2 | Pricing v2 |
| buying ..> listings | «import» |
| pricing ..> listing | «import» |
| promo --|> rule |
| stripe ..|> gateway |
| infra ..> util | «import» |
| market ..> util | «import» |
| pricing-v2 ..> pricing | «merge» |
| note n1 | Infrastructure implements interfaces the model owns; the model never imports it. | infra |
