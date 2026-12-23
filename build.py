from pathlib import Path
import csv
import sys
import os
os.chdir(Path(__file__).resolve().parent)
methods = {
"fan-out": ("One entity reaches at least five peers in a fixed 30-minute window", """
| where Seen >= Cut
| summarize Events=count(), Peers=dcount(Peer), Examples=make_set(Peer,10), Evidence=take_any(Detail) by Entity, Window=bin(Seen,30m)
| where Peers >= 5
| order by Peers desc"""),
"fan-in": ("At least four entities converge on one peer in an hour", """
| where Seen >= Cut
| summarize Entities=dcount(Entity), Examples=make_set(Entity,10), Events=count() by Peer, Window=bin(Seen,1h)
| where Entities >= 4
| order by Entities desc"""),
"new-pair": ("Repeated new pair for an entity with at least ten prior events", """
| where Seen >= Cut
| summarize Hits=count(), First=min(Seen), Last=max(Seen), Evidence=take_any(Detail) by Entity, Peer
| where Hits >= 2
| join kind=leftanti (Events | where Seen < Cut | distinct Entity, Peer) on Entity, Peer
| join kind=inner (Events | where Seen < Cut | summarize History=count() by Entity | where History >= 10) on Entity
| project Entity, Peer, Hits, History, First, Last, Evidence
| order by Hits desc"""),
"surge": ("Daily volume at least triple the prior seven-day average", """
| summarize Prior=countif(Seen < Cut), Recent=countif(Seen >= Cut), Last=max(Seen), Peers=dcountif(Peer,Seen >= Cut) by Entity
| where Prior >= 14 and Recent >= 10
| extend Ratio=round(7.0 * Recent / Prior,2)
| where Ratio >= 3
| order by Ratio desc"""),
"rare-peer": ("Historically single-entity peer now shared by multiple entities", """
| where Seen < Cut
| summarize OldEntities=make_set(Entity,2), Prior=count() by Peer
| where array_length(OldEntities) == 1 and Prior >= 3
| join kind=inner (Events | where Seen >= Cut | summarize NewEntities=make_set(Entity,20), Last=max(Seen) by Peer) on Peer
| where array_length(NewEntities) >= 2
| project Peer, OldEntities, NewEntities, Prior, Last"""),
"recurrent": ("Pair active in six or more distinct hourly buckets spanning twelve hours", """
| where Seen >= Cut
| summarize Hours=dcount(bin(Seen,1h)), First=min(Seen), Last=max(Seen), Hits=count() by Entity, Peer
| where Hours >= 6 and Last - First >= 12h
| order by Hours desc"""),
"unusual-hour": ("Activity in a UTC hour absent from an established entity history", """
| extend Hour=datetime_part("hour", Seen)
| summarize Prior=countif(Seen < Cut), Recent=countif(Seen >= Cut), Last=max(Seen), Sample=make_set_if(Peer,Seen >= Cut,5) by Entity, Hour
| where Prior == 0 and Recent >= 3
| join kind=inner (Events | where Seen < Cut | summarize Days=dcount(bin(Seen,1d)) by Entity | where Days >= 4) on Entity
| project Entity, Hour, Recent, Last, Sample, Days
| order by Recent desc"""),
"dominant": ("One peer accounts for at least 80 percent of a multi-peer entity's volume", """
| where Seen >= Cut
| summarize Hits=count(), Last=max(Seen) by Entity, Peer
| join kind=inner (Events | where Seen >= Cut | summarize Total=count(), Peers=dcount(Peer) by Entity | where Total >= 20 and Peers >= 2) on Entity
| extend Percent=round(100.0 * Hits / Total,1)
| where Percent >= 80
| project Entity, Peer, Hits, Total, Percent, Last
| order by Hits desc"""),
"regularity": ("Repeated pair with low variation in positive inter-event gaps", """
| where Seen >= Cut
| distinct Entity, Peer, Seen
| sort by Entity asc, Peer asc, Seen asc
| extend Gap=iff(Entity == prev(Entity) and Peer == prev(Peer),datetime_diff("second",Seen,prev(Seen)),long(null))
| where Gap > 0
| summarize Gaps=count(), MeanSeconds=avg(Gap), Deviation=stdev(Gap), Last=max(Seen) by Entity, Peer
| where Gaps >= 6 and MeanSeconds between (30 .. 3600)
| extend CV=round(Deviation / MeanSeconds,3)
| where CV <= 0.15
| order by CV asc"""),
"hourly-peak": ("Recent hourly count exceeds the prior active-hour mean by three standard deviations", """
| summarize Hits=count() by Entity, Window=bin(Seen,1h)
| where Window < Cut
| summarize Samples=count(), Baseline=avg(Hits), Spread=stdev(Hits) by Entity
| join kind=inner (Events | where Seen >= Cut | summarize N=count() by Entity, HourBucket=bin(Seen,1h) | summarize Peak=max(N) by Entity) on Entity
| project Entity, Samples, Baseline, Spread, Peak
| where Samples >= 12 and Peak >= 5 and Peak > Baseline + 3.0 * Spread
| extend Excess=round(Peak - Baseline,2)
| order by Excess desc""")}
macros={'@I':'coalesce(tostring(InitiatedBy.user.id),tostring(InitiatedBy.app.servicePrincipalId),tostring(InitiatedBy.app.displayName))','@T':'coalesce(tostring(TargetResources[0].id),tostring(TargetResources[0].displayName))','@A':'DeviceAction in~ ("allow","accept","allowed","permit")','@N':'ActionType == "ConnectionSuccess"','@F':'ActionType in ("FileCreated","FileModified")'}
rows=[]
def emit(slug,title,method,goal,body):
    path=Path('queries')/engine/table/(slug+'_'+method+'.kql')
    path.parent.mkdir(parents=True,exist_ok=True)
    content=f'// {title} — {goal}\n// {engine} | {table}\n// Triage: {note}\n'+body.strip()+'\n'
    path.write_text(content,encoding='utf8')
    rows.append([engine,table,title,method,goal,path.as_posix()])
if len(sys.argv)>1:
    # External exports must already be filtered and normalized to one signal per row.
    import argparse
    a=argparse.ArgumentParser()
    a.add_argument("scenario",choices=[x.split("|")[0] for x in Path("sources.txt").read_text().splitlines() if not x.startswith("#")])
    a.add_argument("analysis",choices=list(methods))
    args=a.parse_args()
    m=args.analysis
    start="Cut - 7d" if m in ("new-pair","surge","rare-peer","unusual-hour","hourly-peak") else "Cut"
    print(f"""let Finish = bin(now(),1h);
let Cut = Finish - 1d;
let Events = HuntEvents_CL
| where TimeGenerated >= {start} and TimeGenerated < Finish
| where Scenario == "{args.scenario}"
| project Seen=TimeGenerated, Entity=tolower(tostring(Entity)), Peer=tolower(tostring(Peer)), Detail=tostring(Detail)
| where isnotempty(Entity) and isnotempty(Peer) and Entity != "-" and Peer != "-";
Events"""+methods[m][1])
    sys.exit()
for line in Path('sources.txt').read_text().splitlines():
    if line.startswith('#'):
        table,note=line[1:].split('|')
        engine='Defender' if table.startswith(('Device','Email')) else 'Sentinel'
        t='Timestamp' if engine=='Defender' else 'TimeGenerated'
        continue
    for token,val in macros.items(): line=line.replace(token,val)
    slug,title,condition,entity,peer,detail=line.split('|')
    for m,(goal,logic) in methods.items():
        start='Cut - 7d' if m in ('new-pair','surge','rare-peer','unusual-hour','hourly-peak') else 'Cut'
        emit(slug,title,m,goal,f'''let Finish = bin(now(),1h);
let Cut = Finish - 1d;
let Events = {table}
| where {t} >= {start} and {t} < Finish
| where {condition}
| project Seen={t}, Entity=tolower(tostring({entity})), Peer=tolower(tostring({peer})), Detail=tostring({detail})
| where isnotempty(Entity) and isnotempty(Peer) and Entity != "-" and Peer != "-";
Events'''+logic)
for line in Path('chains.txt').read_text().splitlines():
    engine,table,slug,title,key,first,second,detail,note=line.split('|')
    t='Timestamp' if engine=='Defender' else 'TimeGenerated'
    emit(slug,title,'sequence','Ordered pair within 30 minutes',f'''let Base = {table}
| where {t} between (ago(24h) .. now())
| where ({first}) or ({second})
| extend Link=tolower(tostring({key}))
| where isnotempty(Link) and Link != "-"
| project Link, Seen={t}, IsFirst=({first}), IsSecond=({second}), Evidence=tostring({detail});
let Earlier = Base | where IsFirst | project Link, StartAt=Seen, BeforeDetail=Evidence
| extend Slot=bin(StartAt,30m);
Base
| where IsSecond
| project Link, EndAt=Seen, AfterDetail=Evidence
| extend Slots=pack_array(bin(EndAt,30m), bin(EndAt,30m)-30m)
| mv-expand Slot=Slots to typeof(datetime)
| join kind=inner (Earlier) on Link, Slot
| where EndAt > StartAt and EndAt <= StartAt + 30m
| summarize arg_max(StartAt, BeforeDetail) by Link, EndAt, AfterDetail
| extend Delay=EndAt-StartAt
| order by EndAt desc''')
with open('catalog.csv','w',newline='',encoding='utf8') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['Engine','Table','Scenario','Analysis','Criteria','File'])
    w.writerows(rows)
Path('INDEX.md').write_text('# Hunt catalog\n\nFilter catalog.csv by table or use the links below.\n\n'+'\n'.join(f'\n## {tab}\n\n'+'\n'.join(f'- [{r[2]} • {r[3]}]({r[5]}) — {r[4]}' for r in rows if r[1]==tab) for tab in sorted(set(r[1] for r in rows)))+'\n',encoding='utf8')
