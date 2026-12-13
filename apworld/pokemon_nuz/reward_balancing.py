"""Experimental C192: generic, reversible, optional post-progression-fill balancing.
No RNG use, no game-specific foreign rules, no progression item swaps.
"""
from collections import Counter, defaultdict
import json
import logging
from BaseClasses import CollectionState, LocationProgressType, ItemClassification
from Fill import swap_location_item
from .nuzlocke_ids import ITEM_NAME_TO_ID

LOG = logging.getLogger(__name__)


def active_players(mw, cls):
    return [p for p in sorted(mw.player_ids)
            if isinstance(mw.worlds[p], cls)
            and mw.worlds[p].options.game_mode.value == 1
            and mw.worlds[p].options.pokemon_reward_balancing.value]


def remember_protected(mw, cls):
    """Before AP's progression balancing and any finalize stages, freeze advancement identities."""
    if active_players(mw, cls):
        mw._nuz_wip_protected = {id(l.item) for l in mw.get_filled_locations()
                                 if l.item.advancement or l.locked}


def sweep(mw):
    """W04 forward semantics, with no unreachable-tail misinterpretation."""
    state = CollectionState(mw)
    pending = set(mw.get_filled_locations())
    spheres, goals = {}, {}
    index = 0
    while True:
        for p in sorted(mw.player_ids):
            if p not in goals and mw.completion_condition[p](state):
                goals[p] = index - 1
        reached = {l for l in pending if l.can_reach(state)}
        if not reached:
            break
        for l in sorted(reached):
            spheres[l] = index
            state.collect(l.item, True, l)
        pending -= reached
        index += 1
    return spheres, goals, state


def network_spheres(mw):
    # AP collapses reachable event chains before each network sphere. Stop before
    # its empty delimiter and unreachable tail, rather than treating tail as reachable.
    result = {}
    for i, sphere in enumerate(mw.get_sendable_spheres()):
        if not sphere:
            break
        result.update((l, i) for l in sphere)
    return result


def goal_boundaries(mw, network, players):
    """Earliest personal goal boundary in native network spheres, after event closure.
    No cross-game rules, no real-time inference. Return -1 if already satisfied.
    """
    state = CollectionState(mw)
    events = {l for l in mw.get_filled_locations()
              if type(l.item.code) is not int or type(l.address) is not int}
    spheres = defaultdict(list)
    for loc, i in network.items():
        spheres[i].append(loc)
    goals = {}
    for i in range(len(spheres) + 1):
        while True:
            done = {l for l in events if l.can_reach(state)}
            if not done:
                break
            for l in sorted(done):
                state.collect(l.item, True, l)
            events -= done
        for p in players:
            if p not in goals and mw.completion_condition[p](state):
                goals[p] = i - 1
        if len(goals) == len(players):
            return goals
        for l in sorted(spheres.get(i, [])):
            state.collect(l.item, True, l)
    return goals


def late_count(counts, goal):
    return sum(n for s, n in counts.items() if s > goal)


def quality(counts):
    times = sorted(s for s,n in counts.items() for _ in range(n))
    occupied = sorted(s for s,n in counts.items() if n > 0)
    return (times[0] if times else 0, times[4] if len(times)>=5 else 0,
            max(counts.values(), default=0),
            max((b-a-1 for a,b in zip(occupied,occupied[1:])), default=0))


def score(counts, opportunities):
    """Integer CDF distance on reachable compatible opportunities; no per-sphere quota."""
    n, m = sum(counts.values()), sum(opportunities.values())
    a = b = total = 0
    for s in sorted(set(counts) | set(opportunities)):
        a += counts.get(s, 0)
        b += opportunities.get(s, 0)
        total += (a*m-b*n)**2
    return total


class SafetyViolation(ValueError):
    """Transaction invariant failed, including when Python runs with -O."""


def require(condition, message):
    if not condition:
        raise SafetyViolation(message)


def estimates(mw, locations, network):
    """Independent coarse native rollouts. No generation RNG or observer inputs."""
    from hashlib import blake2b
    players = sorted(mw.player_ids)
    paths = []
    for trial in range(12):
        state = CollectionState(mw)
        def salt(p, a):
            return blake2b(f'nuz-route-v1/{trial}/{p}/{a}'.encode(), digest_size=8).digest()
        left = {p: sorted((l for l in network if l.player == p),
                         key=lambda l: (salt(p, l.address), l.address)) for p in players}
        events = [l for l in locations if l not in network]
        dates, goals = {}, {}
        # Coarse asynchronous rates. Snapshot at start of each batch.
        widths = {p: 6 if trial % 3 == 0 else (3, 5, 7, 9)[salt(p, 'rate')[0] % 4] for p in players}
        for tick in range(256):
            while events:
                ready = [l for l in events if l.can_reach(state)]
                if not ready:
                    break
                for l in ready:
                    state.collect(l.item, True, l)
                    events.remove(l)
            for p in players:
                if p not in goals and mw.completion_condition[p](state):
                    goals[p] = tick * 6
            batch = []
            for p in players:
                if trial >= 9 and p in goals:
                    continue
                count = 0
                for l in left[p]:
                    if l.can_reach(state):
                        batch.append(l)
                        dates[l] = tick * 6 + count * 6 // widths[p]
                        count += 1
                        if count == widths[p]:
                            break
            if not batch:
                break
            for l in batch:
                require(l.can_reach(state), 'route lost access')
                state.collect(l.item, True, l)
                left[l.player].remove(l)
        if trial < 9 and (len(dates) != len(network) or len(goals) != len(players)):
            return None
        paths.append((dates, goals))
    return paths


def route_plan(paths, p, sources, targets, rewards, network, boundary, original, pair):
    """Budgeted greedy assignment. Return a disjoint list; transaction rechecks it."""
    limit, cluster, caution, spread, drift = (10, 9, 1, 4, 3)
    before = quality(original)
    tail = late_count(original, boundary)
    remaining = list(rewards)
    counts = original.copy()
    routes = paths[:9]
    stop = paths[9:]
    def hazard(l):
        return sum(d[l] > g[p] for d, g in routes) + 2 * sum(l not in d for d, g in stop)
    def mean(l):
        return sum(d[l] for d, g in routes)
    risk = {l: hazard(l) for l in sources + targets}
    average = {l: mean(l) for l in sources + targets}
    def density(l):
        return sum(sum(abs(d[l] - t) < 10 for t in times) for (d, g), times in zip(routes, arrivals))
    candidates = [l for l in sources if network[l] >= caution]
    pool = list(targets)
    moves = []
    for _ in range(limit):
        arrivals = [sorted(d[l] for l in remaining) for d, g in routes]
        crowded = {l: density(l) for l in candidates + pool}
        from bisect import bisect_left
        def coverage(l):
            value = 0
            for (dates, goals), times in zip(routes, arrivals):
                t = dates[l]
                j = bisect_left(times, t)
                k = j + (l in candidates)
                if k < len(times):
                    left = times[j-1] if j else 0
                    value += min(t-left, times[k]-t, 60)
            return value
        room = {l: coverage(l) for l in candidates + pool}
        legal = {}
        best = None
        for x in candidates:
            a = network[x]
            for y in pool:
                b = network[y]
                if risk[y] > risk[x] or (b > a and (not drift or risk[y] or a < 2)):
                    continue
                if average[y] >= average[x] and (not drift or a < 2 or risk[y] or average[y] > average[x] + 450):
                    continue
                if risk[x] > risk[y] and crowded[y] > crowded[x] - 9 + drift:
                    continue
                if risk[x] == risk[y] and crowded[y] >= crowded[x] - 9:
                    continue
                if (a, b) not in legal:
                    test = counts.copy()
                    test[a] -= 1
                    test[b] += 1
                    legal[a, b] = all(u <= v for u, v in zip(quality(test), before)) and late_count(test, boundary) <= tail
                if not legal[a, b]:
                    continue
                gain = 12 * (risk[x] - risk[y]) + cluster * (crowded[x] - 9 - crowded[y])
                gain += spread * (room[y] - room[x]) // 4
                gain += min(6, (average[x] - average[y]) // 90)
                if gain > 0 and (best is None or gain > best[0]) and pair(x, y):
                    best = gain, x, y
        if not best:
            break
        gain, x, y = best
        moves.append((x, y))
        candidates.remove(x)
        pool.remove(y)
        remaining.remove(x)
        remaining.append(y)
        counts[network[x]] -= 1
        counts[network[y]] += 1
    return moves


def balance(mw, cls, *, _test_fail_after_swap=False):
    active = active_players(mw, cls)
    if not active:
        return None
    report = {'schema': 4, 'players': {}, 'status': 'unchanged', 'moves': 0}
    snapshot = []
    identities = {}
    def finish():
        LOG.info('NUZ_BALANCE_WIP %s', json.dumps(report, sort_keys=True, separators=(',', ':')))
        return report
    try:
        # Fail closed for unqualified generic combinations. Plando is not inferred from locked alone.
        if any(w.options.plando_items.value for w in mw.worlds.values()) or any(
                getattr(mw, 'plando_item_blocks', {}).values()):
            report['reason'] = 'plando_present'; return finish()
        # AP stage hooks run in sorted class-name order. Do not modify if an unknown later
        # finalize stage could invalidate the verified state. Individual finalize hooks ran already.
        if any(type(w) is not cls and type(w).__name__ >= cls.__name__ and
               callable(getattr(type(w), 'stage_finalize_multiworld', None)) for w in mw.worlds.values()):
            report['reason'] = 'later_finalize_stage'; return finish()
        if not hasattr(mw, '_nuz_wip_protected'):
            report['reason'] = 'no_protection_snapshot'; return finish()
        protected = mw._nuz_wip_protected
        locations = sorted(mw.get_filled_locations())
        snapshot = [(l, l.item, l.item.location, l.item.classification) for l in locations]
        identities = {id(i): (i.player, i.code, i.name) for _,i,_,_ in snapshot}
        require(len(identities) == len(snapshot), 'duplicate original item identity')
        baseline, goals, full_state = sweep(mw)
        network = network_spheres(mw)
        if len(goals) != len(mw.player_ids) or not mw.fulfills_accessibility():
            report['reason'] = 'baseline_not_accessible'; return finish()
        net_goals = goal_boundaries(mw, network, active)
        if set(net_goals) != set(active):
            report['reason'] = 'goal_boundary_unavailable'; return finish()
        all_nuz = {p for p in mw.player_ids if isinstance(mw.worlds[p], cls)}
        def reward(i):
            return i.player in all_nuz and ITEM_NAME_TO_ID.get(i.name) == i.code and type(i.code) is int
        def movable(l):
            i = l.item
            return (l in baseline and l in network and type(l.address) is int and type(i.code) is int and
                    not l.locked and l.progress_type == LocationProgressType.DEFAULT and
                    not i.advancement and id(i) not in protected and i.player in mw.player_ids and
                    i.name not in mw.early_items.get(i.player, {}) and
                    i.name not in mw.local_early_items.get(i.player, {}) and i.location is l)
        def allowed(l, i):
            return l.item_rule(i) and l.can_fill(full_state, i, check_access=False)
        def pair(a, b):
            return (movable(a) and movable(b) and
                    b.item.classification == ItemClassification.filler and
                    allowed(a, b.item) and allowed(b, a.item))
        eligible = [l for l in locations if movable(l)]
        # Bound exploratory work deterministically. Large worlds remain valid without balancing.
        if len(eligible) > 10000:
            report['reason'] = 'experimental_search_budget'; return finish()
        if len(locations) > 3200 or len(active) > 6 or len(mw.player_ids) > 12:
            report['reason'] = 'route_budget'; return finish()
        paths = estimates(mw, locations, network)
        if not paths:
            report['reason'] = 'route_incomplete'; return finish()
        for p in active:
            all_rewards = [l for l in locations if reward(l.item) and l.item.player == p]
            sources = [l for l in all_rewards if movable(l)]
            targets = [l for l in eligible if not reward(l.item) and any(pair(a, l) for a in sources)]
            opportunities = Counter(network[l] for l in sources + targets)
            counts = Counter(network[l] for l in sources)
            all_counts = Counter(network[l] for l in all_rewards if l in network)
            before_quality = quality(all_counts)
            goal = net_goals[p]
            before_late = late_count(all_counts, goal)
            rejected_quality = 0
            rejected_late = 0
            start_score = score(counts, opportunities)
            current_score = start_score
            original_sources = set(sources)
            domain = set(sources + targets)
            moves = 0
            if len(sources) > 100 or any(l not in network for l in all_rewards):
                raise SafetyViolation('reward budget or reachability')
            plan = route_plan(paths, p, sources, targets, all_rewards, network, goal, all_counts, pair)
            for x, y in plan:
                require(pair(x,y), 'swap legality changed')
                a, b = network[x], network[y]
                swap_location_item(x,y)
                counts[a] -= 1; counts[b] += 1
                all_counts[a] -= 1; all_counts[b] += 1
                moves += 1
                report['moves'] += 1
                if _test_fail_after_swap: raise RuntimeError('injected rollback test')
            current_score = score(counts, opportunities)
            report['players'][str(p)] = {'reward_total':len(all_rewards), 'movable_rewards':len(sources),
                                        'opportunities':dict(opportunities), 'score_before':start_score,
                                        'score_after':current_score, 'moves':moves,
                                        'quality_before':before_quality, 'quality_after':quality(all_counts),
                                        'rejected_quality_candidates':rejected_quality,
                                        'rejected_late_candidates':rejected_late,
                                        'goal_after_sphere':goal,
                                        'late_before':before_late,
                                        'late_after':late_count(all_counts, goal),
                                        'reward_locations_changed':len(original_sources - {l for l in domain if reward(l.item) and l.item.player==p})}
        if not report['moves']:
            report['reason'] = 'no_improving_legal_swap'; return finish()
        # Global transaction verification: identities, ownership, classifications, exact reachable
        # spheres and exact objective spheres; also rerun native accessibility and C185 audit.
        before = {id(i): (l, i, link, c) for l,i,link,c in snapshot}
        require(len(before)==len(snapshot), 'duplicate original item identity')
        require({id(l.item) for l in locations} == set(before), 'item identity changed')
        for l in locations:
            old_l,i,link,c=before[id(l.item)]
            require(l.item is i and i.classification==c, 'item classification changed')
            require((i.player, i.code, i.name) == identities[id(i)], 'item owner/code/name changed')
            if l is not old_l:
                require(not i.advancement and id(i) not in protected and movable(l), 'protected item moved')
                require(not reward(i) or i.player in active, 'disabled reward moved')
                require(reward(i) or c == ItemClassification.filler, 'non-filler donor moved')
                require(allowed(l,i), 'native item rule changed')
                require(i.location is l, 'broken moved item backlink')
            else:
                require(i.location is link, 'unchanged item backlink altered')
        after, final_goals, _ = sweep(mw)
        if after != baseline or final_goals != goals or network_spheres(mw) != network or not mw.fulfills_accessibility():
            raise ValueError('native reachability or objective regression')
        require(goal_boundaries(mw, network, active) == net_goals, 'network objective boundary changed')
        for p in active:
            counts_final = Counter(network[l] for l in locations if l in network and reward(l.item) and l.item.player == p)
            actual = quality(counts_final)
            require(all(new <= old for new,old in zip(actual, report['players'][str(p)]['quality_before'])), 'reward quality regressed')
            require(late_count(counts_final, net_goals[p]) <= report['players'][str(p)]['late_before'], 'post-goal rewards increased')
        from .candidate_zone_access_c68 import audit_playthrough
        audit_playthrough(mw)
        report['status']='applied'
        return finish()
    except Exception as e:
        for l,i,link,c in snapshot:
            l.item=i; i.location=link; i.classification=c
            if id(i) in identities:
                i.player, i.code, i.name = identities[id(i)]
        report['attempted_moves']=report['moves']; report['moves']=0
        report['attempted_players']=report['players']; report['players']={}
        report['status']='rolled_back'; report['reason']=f'{type(e).__name__}: {e}'
        return finish()
