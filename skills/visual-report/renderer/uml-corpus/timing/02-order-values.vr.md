# What value does each part of an order hold over its first hour?

Three value lifelines in the compact form (UML 2.5.1 §17.8, Fig. 17.29). Each band of hexagons shows one value, and the crossings mark the changes. Messages run between the bands at their send and receive times, and a time constraint bounds the shipment. The axis counts minutes with ticks every 10 (Distilled ch. 17).

@timing id=tm-order-values title="Order lifecycle" unit=min tick=10 end=60
| lifeline order | :Order | value |
| lifeline payment | :Payment | value |
| lifeline parcel | :Parcel | value |
| order @ 0 | New |
| order @ 8 | Paid |
| order @ 31 | Shipped |
| order @ 52 | Delivered |
| payment @ 0 | Pending |
| payment @ 6 | Authorised |
| payment @ 20 | Captured |
| parcel @ 10 | Packing |
| parcel @ 22 | Labelled |
| parcel @ 30 | In transit |
| payment@6 > order@8 | paid |
| order@9 > parcel@10 | pack |
| parcel@30 > order@31 | picked up |
| time parcel | 30 | {t..t+30} |
