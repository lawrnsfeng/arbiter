# Which packages of the order service may see which?

Packages drawn with their contents (UML 2.5.1 §12.2.4): a top-level package holding three nested packages, each holding classifiers, the package name in the tab once the package shows its contents; element visibility written before each name (+ public, - private, §12.2.4 PackageableElement visibility); «import» and «access» package dependencies (§12.2.4 PackageImport, the private import) and a realization crossing package borders; a name-only package outside. UML Distilled ch. 7, Packages and Dependencies.

@packages id=layers title="Order service: layers and what they import"
| package app | Order Service | | application |
| package web | Web | app |
| class controller | + OrderController | web |
| class view | - OrderView | web |
| package domain | Domain | app |
| class order | + Order | domain |
| interface repo | + OrderRepository | domain |
| class rules | - PricingRules | domain |
| package data | Persistence | app |
| class sqlrepo | + SqlOrderRepository | data |
| class mapper | - RowMapper | data |
| package util | Utilities |
| package money | Money |
| web ..> domain | «import» |
| sqlrepo ..|> repo |
| data ..> domain | «access» |
| domain ..> money | «import» |
| app ..> util | «import» |
