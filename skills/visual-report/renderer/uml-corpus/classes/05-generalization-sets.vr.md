# How is one person classified along several independent axes?

Multiple and dynamic classification with generalization sets (UML 2.5.1 §9.7.4, §9.9.7): two sets under one general class, each with its own hollow arrowhead (the shared-target style) and named by its discriminator: sex with {complete, disjoint}, and a «dynamic» role set with {overlapping} (which UML reads as incomplete, overlapping), so a person may change role over time. Under Doctor a third set is typed by a powertype (`kind : DoctorKind`, an enumeration whose literals name the subclasses, §9.9.7.3). An abstract general class in italic and a second inheritance level. UML Distilled ch. 5, Multiple and Dynamic Classification, and ch. 3 Generalization.

@classes id=party title="People classified by sex and by role"
| abstract person | Person |
| attr | + name: PersonalName |
| attr | + born: Date |
| op | + {abstract} greeting(): String |
| class female | Female |
| class male | Male |
| class doctor | Doctor |
| attr | + licence: String {readOnly} |
| class nurse | Nurse |
| attr | + ward: Ward [0..1] |
| class surgeon | Surgeon |
| attr | + specialty: Specialty |
| class gp | General Practitioner |
| enum kind | DoctorKind |
| attr | surgeon |
| attr | gp |
| female --|> person | sex {complete, disjoint} |
| male --|> person |
| doctor --|> person | «dynamic» role {overlapping} |
| nurse --|> person |
| surgeon --|> doctor | kind : DoctorKind {complete} |
| gp --|> doctor |
| note n1 | Every person is exactly one of the sex set, and any number of the role set. | person |
