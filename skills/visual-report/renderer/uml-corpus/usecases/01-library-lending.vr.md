# How do members and staff use the library's lending desk?

A use case diagram (UML 2.5.1 §18.1; Distilled ch. 9). Stick-figure actors generalize: Clerk and Librarian are kinds of Staff. A named subject box holds the use cases. Associations carry multiplicities. A shared step is an «include»; an «extend» carries a condition note and names a point in an extension points compartment. Two use cases specialize an abstract one, and a secondary actor stands on the right.

@usecases id=uc-library title="Library lending desk"
| actor member | Member |
| actor clerk | Clerk |
| actor librarian | Librarian |
| actor staff | Staff |
| actor payments | Payment Service | right | box |
| system desk | Lending Desk |
| usecase borrow | Borrow Book | desk | due-date check |
| usecase renew | Renew Loan | desk |
| usecase identify | Identify Member | desk |
| usecase fine | Pay Late Fine | desk |
| usecase search | Search Catalogue | desk | | abstract |
| usecase title | Search by Title | desk |
| usecase author | Search by Author | desk |
| member -- borrow | 1 | 0..* |
| member -- renew |
| member -- search |
| clerk -- borrow |
| librarian -- search |
| clerk --\|> staff |
| librarian --\|> staff |
| borrow include identify |
| renew include identify |
| fine extend borrow | member owes fines | due-date check |
| fine --> payments |
| title --\|> search |
| author --\|> search |
