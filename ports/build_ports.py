from pathlib import Path
root=Path(__file__).resolve().parent
for line in (root.parent/'sources.txt').read_text().splitlines():
    if line.startswith('#'): continue
    slug=line.split('|')[0]
    for engine,ext,template in [('splunk','spl','''index=hunt_events earliest=-24h@h latest=@h scenario="{slug}" entity=* peer=*
| bin _time span=30m
| stats count AS events dc(peer) AS peers by _time entity
| where peers >= 5
| sort 0 - peers'''),('elastic','esql','''FROM hunt-events-*
| WHERE scenario == "{slug}" AND entity IS NOT NULL AND peer IS NOT NULL
  AND @timestamp >= DATE_TRUNC(1 hour, NOW()) - 1 day AND @timestamp < DATE_TRUNC(1 hour, NOW())
| STATS events = COUNT(*), peers = COUNT_DISTINCT(peer) BY entity, window_start = DATE_TRUNC(30 minutes, @timestamp)
| WHERE peers >= 5
| SORT peers DESC''')]:
        folder=root/engine
        folder.mkdir(exist_ok=True)
        (folder/(slug+'.'+ext)).write_text(template.format(slug=slug)+'\n')
