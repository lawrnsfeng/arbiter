# Which parts of the online shop does each outside party touch?

Two subjects side by side (UML 2.5.1 §18.1.4): a storefront and a «subsystem» warehouse, each with its own use cases. Secondary actors stand on the right, one drawn as an «actor» box for a system. One use case uses the classifier rectangle with the ellipse icon and its extension points compartment. An «extend» there names its extension point and has no condition. A note is attached to an actor (Distilled ch. 9).

@usecases id=uc-shop title="Online shop and warehouse"
| actor customer | Customer |
| actor guest | Guest Shopper |
| actor picker | Warehouse Picker |
| actor gateway | Payment Gateway | right | box |
| actor courier | Courier | right |
| system store | Storefront |
| system wh | Warehouse | subsystem |
| usecase browse | Browse Catalogue | store |
| usecase order | Place Order | store | payment; gift wrap | rect |
| usecase track | Track Parcel | store |
| usecase wrap | Wrap as Gift | store |
| usecase pick | Pick Items | wh |
| usecase ship | Hand Over Parcel | wh |
| note n1 | Any visitor without an account counts as a guest. | guest |
| customer -- browse |
| customer -- order | 1 | 0..* |
| customer -- track |
| guest -- browse |
| guest --\|> customer |
| order --> gateway |
| wrap extend order | | gift wrap |
| picker -- pick |
| picker -- ship |
| ship -- courier | 0..* | 1 |
| track -- courier |
