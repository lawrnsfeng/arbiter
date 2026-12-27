# How quickly does the alarm react to a door sensor?

A single state lifeline in the full form (UML 2.5.1 §17.8, Fig. 17.27): the stepped line runs across four named states. An external event arrives as a message, and duration constraints bound the reaction and the siren time. No tick= is given, so the axis picks its own step in milliseconds (Distilled ch. 17).

@timing id=tm-alarm title="Alarm reaction" unit=ms
| lifeline sensor | :Door Sensor | state | Closed; Open |
| lifeline alarm | :Alarm | state | Disarmed; Armed; Triggered; Sounding |
| sensor @ 0 | Closed |
| sensor @ 120 | Open |
| sensor @ 480 | Closed |
| alarm @ 0 | Armed |
| alarm @ 150 | Triggered |
| alarm @ 200 | Sounding |
| alarm @ 650 | Disarmed |
| sensor@120 > alarm@150 | open |
| duration alarm | 150..200 | {0..50} |
| duration alarm | 200..650 | {d <= 500} |
| time alarm | 650 | t = now |
