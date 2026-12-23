# Working across SIEMs

Kusto queries require a Kusto execution engine. Kibana KQL is a different language. For external data, either ingest normalized events into a Kusto workspace or implement the aggregation in the product's native language. No connector, credential or automatic ingestion is included.

## Event contract

Apply the matching event predicate in [sources.txt](../sources.txt) upstream. One row represents one matching event. Source sections begin with a table name. Each row lists scenario slug, title, predicate, entity, peer and detail. The macros are expanded in the corresponding standalone KQL. Use event time in UTC and omit missing keys, blank strings and dashes. Lowercase both keys. Preserve the original data separately for investigation. Partition tenants and sources to avoid collisions. Avoid importing sensitive payloads.

| Concept | Sentinel custom table HuntEvents_CL | Splunk index hunt_events | Elastic hunt-events-* |
|---|---|---|---|
| Event time | TimeGenerated (datetime) | _time | @timestamp (date) |
| Scenario slug | Scenario (string) | scenario | scenario (keyword) |
| First grouping key | Entity (string) | entity | entity (keyword) |
| Second grouping key | Peer (string) | peer | peer (keyword) |
| Triage context | Detail (string) | detail | detail (keyword) |

Example for failed-signins: map an unsuccessful authentication to source IP as entity, account as peer, and error code as detail. Exclude incomplete MFA challenges if your policy counts only credential rejection.

~~~sh
python3 build.py failed-signins fan-out > hunt.kql
~~~

This prints a custom-table Kusto query for any of the 50 scenarios and 10 methods. Use --help for the names. The 10 sequence hunts require their original schemas. Run sample.kusto directly to try the example without ingestion.

## Native starters and translation paths

- [Splunk SPL](splunk/failed-signins.spl) and [Elastic ES|QL](elastic/failed-signins.esql) include 50 fan-out searches each. They use the contract above. Configure field extraction or keyword mappings first. The 100 searches cover a single method and are excluded from the 510 KQL count. Check search time zone, boundary alignment and cardinality precision.
- IBM QRadar, Google Security Operations, ArcSight, Sumo Logic, LogRhythm and other platforms require local mapping. For a native implementation, filter matching events, group by entity and event-time half-hour, count distinct peers and retain groups with at least five peers. Validate against the sample before adapting more methods. No native searches are supplied for these platforms.
- For firewall products sending CEF to Sentinel, check CommonSecurityLog field population and vendor action mapping before using the network hunts.

[Splunk stats](https://help.splunk.com/en/splunk-enterprise/search/spl-search-reference/9.4/search-commands/stats) · [Elastic STATS](https://www.elastic.co/docs/reference/query-languages/esql/commands/stats-by)
