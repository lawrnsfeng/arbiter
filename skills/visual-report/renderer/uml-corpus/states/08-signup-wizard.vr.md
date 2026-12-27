# How does a sign-up wizard nest its steps, pause, and resume where it left off?

Composite states nest three deep (UML 2.5.1 §14.2.4.4). Default entry runs through each level's initial pseudostate; an explicit entry targets a substate two levels down. A deep substate exits straight to a sibling of its ancestor; group transitions leave from the outer border. A shallow history H resumes the last active step, or takes its default transition (§14.2.4.6). UML Distilled ch. 10, superstates and history.

@states id=signup title="Sign-up wizard with nested steps and history"
| initial i |
| state wizard | Sign-up wizard |
| wizard | exit / save draft |
| initial w0 | | wizard |
| history h | | wizard |
| state details | Your details | wizard |
| initial d0 | | details |
| state name | Name | details |
| state address | Address | details |
| initial a0 | | address |
| state postcode | Postcode | address |
| state street | Street | address |
| state plan | Choosing plan | wizard |
| state paused | Paused |
| state member | Member created |
| final f |
| i --> wizard |
| w0 --> details |
| d0 --> name |
| name --> address | next |
| a0 --> postcode |
| postcode --> street | found(addr) |
| street --> plan | next |
| plan --> h | back |
| wizard --> paused | close tab |
| paused --> h | resume |
| h --> details |
| paused --> postcode | edit address |
| plan --> member | confirm [terms ticked] |
| wizard --> f | cancel |
| member --> f |
