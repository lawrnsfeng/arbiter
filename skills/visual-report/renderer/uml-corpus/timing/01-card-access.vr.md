# How long may a card reader keep a visitor waiting at the door?

A timing diagram with three lifelines in an sd frame (UML 2.5.1 §17.8, Fig. 17.30). Two state lifelines draw stepped lines across named states; the door is a value lifeline in the compact form. Messages run between lifelines at their send and receive times. It shows a duration constraint {d..3*d} and a duration observation d. A time observation t = now and a time constraint {t..t+3} sit on the time axis in seconds (Distilled ch. 17).

@timing id=tm-access title="Card access" unit=s tick=1 end=14
| lifeline user | :Visitor | state | Idle; WaitCard; WaitAccess; Inside |
| lifeline reader | :Card Reader | state | Idle; HasCard; Checking |
| lifeline door | :Door | value |
| user @ 0 | Idle |
| user @ 1 | WaitCard |
| user @ 3 | WaitAccess |
| user @ 9 | Inside |
| user @ 12 | Idle |
| reader @ 0 | Idle |
| reader @ 2 | HasCard |
| reader @ 4 | Checking |
| reader @ 7 | Idle |
| door @ 0 | Locked |
| door @ 7 | Open |
| door @ 11 | Locked |
| user@1 > reader@2 | insert card |
| reader@7 > door@7 | unlock | call |
| door@8 > user@9 | click |
| duration user | 3..9 | {d..3*d} |
| duration reader | 4..7 | d |
| time reader | 7 | t = now |
| time door | 11 | {t..t+3} |
