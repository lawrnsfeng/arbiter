# @packages: notation coverage

Every notation element of UML 2.5.1 package diagrams (ch. 12 Packages, with the dependency notation of §7.7 and the
comments of §7.2), and every situation UML Distilled (3rd ed.) ch. 7 shows, with the case that shows it. Case files are
in this folder.

| Notation | UML 2.5.1 | Distilled | Case |
| --- | --- | --- | --- |
| Package as a tab folder | §12.2.4 | ch. 7 Packages | 01, 02, 03, 04 |
| Package showing its contents, name in the tab | §12.2.4 | ch. 7 | 01, 04 |
| Package showing its name only, name in the body | §12.2.4 | ch. 7 | 01 (Utilities), 02, 03 |
| Packages nested inside packages, drawn inside | §12.2.4 | ch. 7 | 01 (two levels), 04 (three levels) |
| Classifiers inside a package (class, abstract class, interface, enumeration) | §12.2.4 | ch. 7 | 01, 04 |
| Nesting by the containment line with the circle-plus at the owner | §12.2.4, Fig. 12.4 | ch. 7 | 03 |
| Element visibility + public, - private | §12.2.4, §7.4.4 | ch. 7 | 01, 03, 04 |
| Fully qualified name `Package::Element` | §7.4.4 | ch. 7 | 03 (Common::Money) |
| Keyword on a package «model», «application» | §12.3, Annex C | ch. 7 | 01, 03, 04 |
| Package property string {uri=…} | §12.2.4 URI | ch. 7 | 04 |
| Package dependency (dashed line, open arrowhead) | §7.7.4 | ch. 7 Packages and Dependencies | 01, 02, 04 |
| Package import «import» (public) | §12.2.4 PackageImport | ch. 7 | 01, 02, 04 |
| Package import «access» (private) | §12.2.4 PackageImport | ch. 7 | 01, 02 |
| Element import (a package importing one element) | §12.2.4 ElementImport | ch. 7 | 04 (Pricing imports Listing) |
| Package merge «merge» | §12.2.3 PackageMerge | — | 02, 04 |
| «use» between packages and between owned elements | §7.7.4 | ch. 7 | 02, 03 |
| Realization across package borders (interface in one package, implementation in another) | §10.4.4 | ch. 7 Implementing Packages | 01, 04 |
| Generalization between classifiers in a package | §9.9.7 | ch. 7 | 04 |
| A package dependency graph, layered and acyclic | §7.7.4 | ch. 7 Packages and Dependencies | 02 |
| Note anchored to a package | §7.2.4 | ch. 7 | 02, 04 |
| A system split into packages near the element budget | ch. 12 | ch. 7 Package Aspects | 04 |

## Out of scope

| Notation | Why |
| --- | --- |
| Profiles, stereotype definitions and «apply» (§12.3) | Profile diagrams are a language-extension tool; UML Distilled ch. 7 does not use them. |
| Element import with an alias (§12.2.4) | Not used in UML Distilled; the alias can be written in the dependency label. |
| Members listed by name inside a package without boxes (§12.2.4 textual form) | Shown here as name-only boxes, which every Distilled package figure uses. |
| Interface balls and sockets on package members | Drawn in @classes, where the classifier is shown in full. |
