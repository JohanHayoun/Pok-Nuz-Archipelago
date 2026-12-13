"""C70 lab access gates. Traversal alternatives use actual AP directed entrance rules.
Uncovered/ambiguous objectives retain C67 behavior and are explicitly audited; not a release.
"""
import collections,json,logging,pkgutil

def traversal_plan(spec, maps, internal, edges):
    members=set(spec['members']); required=frozenset(spec['required']); graph=collections.defaultdict(list)
    def resolve(c):
        a,n,b=c; e=edges.get(n)
        return e if e is not None and e.parent_region.name==a and e.connected_region is not None and e.connected_region.name==b else None
    for c in internal:
        a,_,b=c
        if maps.get(a) in members and maps.get(b) in members and (e:=resolve(c)) is not None:graph[a].append(e)
    ports=collections.defaultdict(list)
    for p in spec['ports']:
        for c in p['candidates']:
            if (e:=resolve(c)) is not None:ports[p['mode']].append((p['side'],e))
    return graph,ports,required

def traversal_possible(plan,maps,state):
    graph,ports,required=plan
    # Separate BFS for each distinct physical ingress. Visited includes required-map witness.
    for side,entry in ports['entry']:
        if not entry.parent_region.can_reach(state) or not entry.access_rule(state):continue
        r=entry.connected_region.name; queue=collections.deque([(r,required&{maps[r]})]);seen=set(queue)
        while queue:
            r,mask=queue.popleft()
            for out_side,e in ports['exit']+ports['terminal']:
                if e.parent_region.name==r and (out_side=='terminal' or side!=out_side) and mask==required and e.access_rule(state):return True
            for e in graph[r]:
                b=e.connected_region.name; key=(b,mask|(required&{maps[b]}))
                if key not in seen and e.access_rule(state):seen.add(key);queue.append(key)
    return False

def apply_access(world,location_rules,regional_rules):
    if world.options.game_mode.value!=1:return
    from rule_builder.rules import CanReachRegion, Has, False_, True_
    from .logic import HasOldRod, HasGoodRod, HasSuperRod
    from .entrances import entrances_randomized
    cat=json.loads(pkgutil.get_data(__package__,'candidate_zone_access_catalog_c68.json'))
    maps=cat['region_maps']; regions={r.name:r for r in world.multiworld.get_regions(world.player)}
    edges={e.name:e for r in regions.values() for e in r.exits}; audit={}
    # Entrance randomization changes physical port topology after set_rules. No false proof.
    if entrances_randomized(world) or world.options.shuffle_dungeons.value:
        logging.warning('C70 access audit P%s unsupported entrance randomization: retaining laboratory legacy access',world.player)
        return
    world.nuzlocke_legacy_rules={}
    for zone in sorted(world.nuzlocke_selection):
        name='Nuzlocke : '+zone;loc=world.get_location(name);world.nuzlocke_legacy_rules[zone]=loc.access_rule
        if not world.options.nuzlocke_check_mode.value or zone=='Safari Zone':
            terminal=cat['terminal_landmarks'].get(zone)
            if terminal is not None:
                region=terminal['ap_region']
                if region not in regions:audit[zone]='legacy: unresolved landmark region';continue
                # The actual location/legendary event region supplies entrance and
                # HM/event prerequisites; do not require collecting or battling it.
                world.set_rule(loc,location_rules[name]&CanReachRegion(region)&regional_rules.get(region,True_()))
                audit[zone]='landmark';continue
            spec=cat['traversals'].get(zone)
            if spec is None:audit[zone]='legacy: no native catalogue';continue
            # Unmapped exits do not create imaginary alternatives; report incomplete coverage.
            plan=traversal_plan(spec,maps,cat['internal'],edges)
            if zone=='Safari Zone':
                # Native terminal succeeds whenever the actual secret house is reached, including Continue.
                terminal=[e.connected_region.name for _,e in plan[1]['terminal']]
                if len(set(terminal))!=1:audit[zone]='legacy: unresolved terminal';continue
                world.set_rule(loc,location_rules[name]&CanReachRegion(terminal[0]));audit[zone]='terminal';continue
            if not plan[1]['entry'] or not plan[1]['exit'] or spec['unresolved']:
                audit[zone]='legacy: unresolved ports';continue
            # Keep all historical location constraints; evaluate real edge access dynamically after rules.
            old=loc.access_rule
            loc.access_rule=lambda state,old=old,plan=plan: old(state) and traversal_possible(plan,maps,state)
            audit[zone]='traversal'
        else:
            c=cat['challenges'][zone]; rule=True_()
            if c['kind'] in ('trainers','gym'):
                if c['missing'] or not c['targets'] or any(not any(r in regions for r,_ in t['alternatives']) for t in c['targets']):
                    audit[zone]='legacy: unresolved trainer flags';continue
                for t in c['targets']:
                    alternatives=False_()
                    for r,n in t['alternatives']:
                        if r in regions:alternatives |= CanReachRegion(r)&location_rules[n]&regional_rules.get(r,True_())
                    rule &= alternatives
            else:
                rule=False_(); count=0
                for r,method in c['targets']:
                    target=f'{r} ({method.title()} Encounters)'
                    if target not in regions:continue
                    alternative=CanReachRegion(target)&regional_rules.get(target,True_())
                    if method=='fishing':alternative &= HasOldRod()|HasGoodRod()|HasSuperRod()
                    rule |= alternative;count+=1
                if not count:audit[zone]='legacy: no encounter region';continue
            world.set_rule(loc,location_rules[name]&rule);audit[zone]=c['kind']
    logging.info('C70 access audit P%s %s',world.player,json.dumps(audit,sort_keys=True))
    world.nuzlocke_access_audit=audit


def audit_playthrough(multiworld):
    """Independent forward collection in the real generated graph; no all-items assumption."""
    from BaseClasses import CollectionState
    worlds={p:w for p,w in multiworld.worlds.items() if hasattr(w,'nuzlocke_access_audit')}
    if not worlds:return
    state=CollectionState(multiworld); pending=set(multiworld.get_filled_locations()); first={p:{} for p in worlds}; delayed={p:{} for p in worlds}; steps=0
    while pending:
        steps+=1
        for p,w in worlds.items():
            for z,old in w.nuzlocke_legacy_rules.items():
                if z in first[p]:continue
                loc=w.get_location('Nuzlocke : '+z)
                if loc.parent_region.can_reach(state) and old(state) and not loc.can_reach(state):delayed[p].setdefault(z,steps)
        reached={loc for loc in pending if loc.can_reach(state)}
        if not reached:break
        for loc in reached:
            if loc.player in worlds and loc.name.startswith('Nuzlocke : '):first[loc.player][loc.name.removeprefix('Nuzlocke : ')]=steps
        for loc in sorted(reached):state.collect(loc.item,True,loc)
        pending-=reached
    for p,w in worlds.items():
        missing=sorted(set(w.nuzlocke_selection)-set(first[p]));report={'first':first[p],'legacy_early':delayed[p],'missing':missing,'spheres':steps,'goal':bool(multiworld.completion_condition[p](state)),'all_pending_count':len(pending)}
        logging.info('C70 forward audit P%s %s',p,json.dumps(report,sort_keys=True))
        if missing or not report['goal']:raise ValueError(f'C70 forward audit failed P{p}: {report}')
