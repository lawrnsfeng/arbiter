# What does every party do in a clinic's booking system?

A stress case near the soft budgets of 15 elements and 20 relations (UML 2.5.1 ch. 18; Distilled ch. 9). Four actors stand on two sides of one subject with ten use cases. «include», «extend» and generalization mix with multiplicities and a navigable association.

@usecases id=uc-clinic title="Clinic booking system"
| actor patient | Patient |
| actor nurse | Nurse |
| actor doctor | Doctor |
| actor insurer | Insurance Provider | right | box |
| system clinic | Clinic Booking |
| usecase book | Book Appointment | clinic | waitlist |
| usecase cancel | Cancel Appointment | clinic |
| usecase find | Find Free Slot | clinic |
| usecase login | Sign In | clinic |
| usecase wait | Join Waitlist | clinic |
| usecase claim | Submit Claim | clinic |
| usecase record | Update Record | clinic | | abstract |
| usecase vitals | Record Vitals | clinic |
| usecase notes | Write Notes | clinic |
| usecase prescribe | Prescribe | clinic |
| patient -- book | 1 | 0..* |
| patient -- cancel |
| nurse -- vitals |
| doctor -- notes |
| doctor -- prescribe |
| nurse -- book |
| book include find |
| book include login |
| cancel include login |
| wait extend book | no free slot | waitlist |
| vitals --\|> record |
| notes --\|> record |
| prescribe include notes |
| prescribe include claim |
| claim -- insurer | 0..* | 1 |
| doctor --\|> nurse |
