# Security KQL | SOC hunting library

[Browse 510 hunts](INDEX.md) · [Filter the CSV](catalog.csv) · [SIEM mappings](ports/README.md) · [Schemas](references.md)

Use these queries to investigate security telemetry. Each file is standalone. Select the engine before copying a query.

| Engine | Queries | Sources |
|---|---:|---|
| Microsoft Sentinel Logs | 307 | SigninLogs, AuditLogs, SecurityEvent, CommonSecurityLog, AzureActivity, OfficeActivity |
| Microsoft Defender XDR Advanced Hunting | 203 | DeviceProcessEvents, DeviceNetworkEvents, DeviceFileEvents, EmailEvents |

**Coverage.** 50 event scenarios × 10 analytical methods, plus 10 ordered event correlations. The 510 files share techniques and represent 60 scenarios. No tenant data or credentials are included. The queries are hunting hypotheses. They have passed local structural checks only and require validation on your own telemetry.

## Three places to start

1. [Failed sign-ins across accounts](queries/Sentinel/SigninLogs/failed-signins_fan-out.kql) groups failures by IP over fixed half-hours. Inspect the result codes, NAT ranges and nearby successes before escalating.
2. [New download relationships](queries/Sentinel/OfficeActivity/download_new-pair.kql) highlights repeated access to an object absent from a user's seven-day history. Confirm file sensitivity and recent project moves.
3. [Office shell followed by task creation](queries/Defender/DeviceProcessEvents/shell-task_sequence.kql) pairs events by device. Verify process ancestry and user before attributing the task to the shell.

## Running a hunt

Open Logs for the Sentinel workspace or Advanced Hunting for Defender. Confirm the table contains recent events and set the portal time picker to at least nine days for baseline hunts. Paste one complete file. If results are empty, test the source predicate alone and check field population, action names, collection coverage and licensing. Restrict the initial scope to a known group of hosts or users on large tenants.

The ten methods cover entity fan-out, peer fan-in, new pairs, daily surges, rare shared peers, recurrence, unusual UTC hours, peer dominance, regular intervals and hourly peaks. Entity and peer are the two grouping fields shown in each file's project clause. A peer may be a user, IP, file or application. Evidence samples are illustrative. Missing or dash-valued pairs are excluded. Lowercasing identifiers can merge case-sensitive paths. Directory audit hunts inspect the first target only. CEF actions vary by product.

**Time and cost.** The standard window is the last 24 completed UTC hours, excluding the current partial hour. Historical hunts add the preceding seven days. Hourly baselines ignore empty hours. Fixed bins can split bursts. Distinct counts can be approximate. Ordering large tables and repeating joins can be expensive. Sequence hunts use a rolling day, retain the latest qualifying predecessor per link, end time and detail, and require a positive delay of at most 30 minutes. Multiple events may share a key without being causally connected.

## Validation before scheduling

- For fan-out, replay five distinct peers on one entity within one half-hour, then test four and repeated duplicates. Expect only the five-peer group. See [sample](ports/sample.kusto).
- For each sequence, test forward, reversed and 31-minute pairs. Only the forward pair within 30 minutes should qualify. Check missing keys and duplicate events.
- Compare findings with approved changes and known benign automation. Measure false positives over several business cycles and adjust thresholds per population. Avoid turning low-volume hunts into automatic blocking.
- For scheduled rules, design deduplication, entity mapping, latency handling and alert thresholds separately. Defender custom detections may require original event identifiers that aggregated results omit.

## Maintenance

Use Python 3.10+ from the repository root. Edit sources.txt, chains.txt or build.py and regenerate. The generator overwrites matching generated files. Remove obsolete files explicitly.

~~~sh
python3 build.py
python3 ports/build_ports.py
python3 check.py
~~~

CI repeats the build and checks for drift. Checks cover inventory, file paths, distinct query bodies excluding comments, expected tables and clocks, placeholders and balanced delimiters. They do not compile Kusto or execute live searches.
