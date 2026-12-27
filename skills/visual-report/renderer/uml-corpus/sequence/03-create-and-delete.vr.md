# How are a query and its statement created and destroyed?

Creating and deleting participants, as UML Distilled ch. 4 shows them: lifelines whose heads start at the create message mid-diagram (UML 2.5.1 §17.4.3, MessageSort createMessage), a delete message ending its target in a destruction occurrence X (§17.4.3 deleteMessage, §17.2.3 DestructionOccurrenceSpecification), a lifeline that destroys itself, asynchronous messages to the database, notes on a lifeline and on a message (§7.4 Comment), and a phase band separating set-up from clean-up.

@sequence id=seq-query-lifecycle title="Run a stock query"
| actor h | :QueryHandler |
| actor q | query:StockQuery |
| actor s | stmt:DbStatement |
| actor db | :Database |
| note db | shared connection pool |
| * > h | queryStock(sku) |
| h > q | new(sku) | create |
| h > q | execute() |
| q > s | new(sql) | create |
| q > s | run() |
| s > db | select | async |
| db > s | rows | async |
| s > q | results | return |
| destroy s |
| phase | Clean up |
| q > h | stock = 42 | return |
| h > q | dispose() | delete |
| note | the handler owns the query's lifetime |
