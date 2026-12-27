# How do five machines in a packing line hand work to each other?

A stress case near the lifeline budget (UML 2.5.1 §17.8; Distilled ch. 17). Five lifelines mix both forms: three state lifelines and two value lifelines. Eight messages hand work down the line, with duration constraints, a duration observation and time observations.

@timing id=tm-packing title="Packing line" unit=s tick=2 end=24
| lifeline conveyor | :Conveyor | state | Stopped; Running |
| lifeline scanner | :Scanner | state | Idle; Reading; Error |
| lifeline picker | :Pick Robot | state | Idle; Picking; Placing |
| lifeline box | :Box | value |
| lifeline label | :Label Printer | value |
| conveyor @ 0 | Stopped |
| conveyor @ 1 | Running |
| conveyor @ 9 | Stopped |
| conveyor @ 13 | Running |
| scanner @ 0 | Idle |
| scanner @ 2 | Reading |
| scanner @ 4 | Idle |
| scanner @ 14 | Reading |
| scanner @ 15 | Error |
| scanner @ 17 | Idle |
| picker @ 0 | Idle |
| picker @ 5 | Picking |
| picker @ 8 | Placing |
| picker @ 11 | Idle |
| box @ 0 | Empty |
| box @ 8 | Filling |
| box @ 11 | Full |
| box @ 18 | Sealed |
| label @ 0 | Ready |
| label @ 12 | Printing |
| label @ 16 | Done |
| conveyor@2 > scanner@2 | item |
| scanner@4 > picker@5 | sku |
| picker@8 > box@8 | place |
| box@11 > label@12 | print |
| picker@9 > conveyor@9 | stop | call |
| label@16 > box@18 | applied | async |
| scanner@15 > conveyor@16 | jam | async |
| conveyor@13 > scanner@14 | next item |
| duration picker | 5..11 | {3..6} |
| duration scanner | 15..17 | d |
| time conveyor | 9 | t = now |
| time label | 16 | {t..t+2} |
