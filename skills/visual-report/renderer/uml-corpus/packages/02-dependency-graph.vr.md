# Which packages depend on which across the whole store, and where do cycles hide?

A package dependency graph of name-only packages (UML 2.5.1 §12.2.4: a package drawn as a tab folder with its name in the body when its contents are not shown), the general dependency arrow between packages (§7.7.4) and its keywords «import» (public), «access» (private) and «use», a «merge» between two versions of a package (§12.2.3 PackageMerge), and a note that names the layering rule. UML Distilled ch. 7, Packages and Dependencies (the package dependency diagram and its acyclic rule).

@packages id=deps title="Store packages and their dependencies"
| package ui | Storefront UI |
| package admin | Admin UI |
| package checkout | Checkout |
| package catalog | Catalog |
| package orders | Orders |
| package payments | Payments |
| package shipping | Shipping |
| package common | Common |
| package orders-v2 | Orders v2 |
| ui ..> catalog | «import» |
| ui ..> checkout | «import» |
| admin ..> orders | «access» |
| admin ..> catalog | «access» |
| checkout ..> orders | «import» |
| checkout ..> payments | «use» |
| orders ..> shipping | «import» |
| orders-v2 ..> orders | «merge» |
| payments ..> common | «import» |
| shipping ..> common | «import» |
| catalog ..> common | «import» |
| note rule | Dependencies point down only: no package imports a package above it. | ui |
