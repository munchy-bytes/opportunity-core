#!/usr/bin/env python3
"""Offline starter validator. No network, no publishing, no claims verified here."""
import argparse, json, sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
ROOT=Path(__file__).resolve().parents[1]
SC={p.name.split('.')[0]:json.loads(p.read_text()) for p in (ROOT/'schemas').glob('*.schema.json')}
REG=Registry().with_resources((s['$id'],Resource.from_contents(s)) for s in SC.values())
def dt(v):return datetime.fromisoformat(v.replace('Z','+00:00'))
def validate(folder,now=None):
    now=now or datetime.now(timezone.utc); errors=[]; tables={}
    for name in ['organization','source','program','opportunity']:
        rows=json.loads((folder/(name.replace('opportunity','opportunitie')+'s.json')).read_text()); table={}; tables[name]=table
        v=Draft202012Validator(SC[name],registry=REG,format_checker=FormatChecker())
        for r in rows:
            ident=r.get('id','?'); problems=list(v.iter_errors(r))
            errors.extend(f'{name} {ident}: /{"/".join(map(str,e.absolute_path))}: {e.message}' for e in problems)
            if ident in table: errors.append(f'DQ-01 duplicate {name} ID {ident}')
            if not problems: table[ident]=r
    if errors:return errors
    org,src,prog,opp=[tables[x] for x in ['organization','source','program','opportunity']]
    for s in src.values():
        if s['organization_id'] not in org:errors.append(f'{s["id"]}: unknown organization')
        if s['enabled'] and (s['access_status']!='allowed' or s['reuse_status'] not in ['link_only','metadata_allowed'] or not s['reviewed_at'] or not s['reviewer'] or not s['terms_url']):errors.append(f'{s["id"]}: enabled without approved access/reuse review')
    for p in prog.values():
        if p['organization_id'] not in org:errors.append(f'{p["id"]}: unknown organization')
    disciplines={x['id'] for x in json.loads((ROOT/'data/disciplines.json').read_text())}
    signatures=set()
    for r in opp.values():
        i=r['id']; d=r['details']; p=prog.get(r['program_id']); v=r['verification']; pub=r['publication']; a=r['application']; dl=a['deadline']; t=r['type']
        def fail(msg):errors.append(f'{i}: {msg}')
        if r['organization_id'] not in org or not p or p['organization_id']!=r['organization_id'] or p['type']!=t:fail('DQ-01 inconsistent entity reference')
        if set(r['disciplines'])-disciplines:fail('unknown discipline')
        for e in r['evidence']:
            if e['source_id'] not in src:fail('unknown evidence source')
            if dt(e['observed_at'])>now:fail('future evidence')
            for pointer in e['paths']:
                try:
                    node=r
                    for token in pointer[1:].split('/'):
                        token=token.replace('~1','/').replace('~0','~');node=node[int(token)] if isinstance(node,list) else node[token]
                except (KeyError,IndexError,TypeError,ValueError):fail('unresolved evidence path '+pointer)
        if v['last_verified'] and (dt(v['last_verified'])>now or not v['last_attempt'] or dt(v['last_verified'])>dt(v['last_attempt'])):fail('inconsistent verification timestamps')
        if v['status']=='human_reviewed' and not v['reviewer']:fail('human review requires reviewer')
        for label,deadline in [('application',dl)]+([(x,d[x]) for x in ['claim_deadline','redemption_deadline']] if t=='certification' else []):
            if deadline['kind']=='fixed' and bool(deadline['date'])==bool(deadline['timestamp']):fail(label+' fixed deadline needs exactly one date or timestamp')
            if deadline['kind']!='fixed' and (deadline['date'] or deadline['timestamp']):fail(label+' nonfixed deadline cannot carry date')
            if deadline['timezone']:
                from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
                try:ZoneInfo(deadline['timezone'])
                except ZoneInfoNotFoundError:fail('invalid IANA timezone')
        if a['opens_on'] and dl['date'] and a['opens_on']>dl['date']:fail('opening after deadline')
        if r['eligibility']['geography']=='restricted' and not r['eligibility']['countries'] and not r['eligibility']['residency'] and not r['eligibility']['restrictions']:fail('restricted geography unspecified')
        if pub['status']=='archived' and (not pub['archived_on'] or not pub['reason']):fail('archive reason/date required')
        if pub['status']!='published':continue
        sig=(r['program_id'],a['official_url'],dl['date'],dl['timestamp'],tuple(sorted(r['eligibility']['countries'])),d.get('external_reference'))
        if sig in signatures:fail('DQ-06 possible duplicate active offer/cycle; review')
        signatures.add(sig)
        if r['lifecycle'] not in ['open','rolling','upcoming'] or v['status'] not in ['automated','human_reviewed'] or not v['last_verified']:fail('not eligible for active publication')
        if not a['apply_url']:fail('missing application URL')
        if r['lifecycle']=='rolling' and dl['kind']!='rolling':fail('rolling deadline mismatch')
        if dl['kind']=='unknown':fail('unknown application timing')
        if r['eligibility']['geography']=='unknown':fail('unknown geographic eligibility')
        # Conservative TTL for dated calls; near-deadline freshness and source-local date checks.
        days=7 if t in ['phd','scholarship'] or dl['kind']=='fixed' or (t=='certification' and any(d[x]['kind']=='fixed' for x in ['claim_deadline','redemption_deadline'])) else 30
        if dl['timestamp']:
            delta=(dt(dl['timestamp'])-now).total_seconds()/86400
            if delta<0:fail('elapsed deadline')
            elif delta<=7:days=1
        elif dl['date']:
            from zoneinfo import ZoneInfo
            local=now.astimezone(ZoneInfo(dl['timezone'])).date() if dl['timezone'] else now.date()
            delta=(datetime.fromisoformat(dl['date']).date()-local).days
            if delta<0:fail('date-only deadline elapsed or requires timezone review')
            elif delta<=7:days=1
        if v['last_verified'] and (now-dt(v['last_verified'])).total_seconds()>days*86400:fail('stale verification')
        required={'/title','/organization_id','/application/apply_url','/application/deadline','/lifecycle','/eligibility','/details/subtype'}
        if t=='certification':
            required|={'/details/assessment_confirmed','/details/offer_class','/details/final_price','/details/mandatory_extra_cost','/details/purchase_required'}
            if d['assessment_confirmed'] is not True:fail('assessment unconfirmed')
            if d['offer_class']=='free' and not(d['final_price']==0 and d['mandatory_extra_cost']==0 and d['purchase_required'] is False):fail('free classification unsupported')
            if d['offer_class']=='discount':
                required.add('/details/discount_percent')
                if d['discount_percent'] is not None and not 0<d['discount_percent']<100:fail('discount must be partial')
                if d['original_price'] is not None and d['final_price'] is not None:
                    if not 0<d['final_price']<d['original_price'] or not d['currency']:fail('inconsistent discount price')
                    elif d['discount_percent'] is not None and abs(Decimal(str(d['discount_percent']))-(1-Decimal(str(d['final_price']))/Decimal(str(d['original_price'])))*100)>Decimal('0.5'):fail('inconsistent discount percent')
            if d['offer_class'] not in ['free','discount']:fail('offer outside active free/discount scope')
        elif t=='writing':
            required|={'/details/compensation_status','/details/compensation'}
            if d['compensation_status']!='confirmed_paid':fail('cash payment not confirmed')
        elif t=='scholarship':
            required|={'/details/lebanon_access','/details/funding_type','/details/covered_costs'}
            if d['lebanon_access'] is not True or d['funding_type']=='unknown':fail('Lebanon access/funding not established')
            if d['funding_type']=='full_funding' and not {'tuition','living_expenses'}.issubset(set(d['covered_costs'])):fail('full funding coverage not established')
        else:
            required|={'/details/funding_type','/details/covered_costs'}
            if d['funding_type'] not in ['salaried','full_funding','funding_confirmed_coverage_unknown']:fail('outside funded PhD pilot')
            if d['funding_type']=='full_funding' and not {'tuition','living_expenses'}.issubset(set(d['covered_costs'])):fail('full funding coverage not established')
        for key in ['compensation','stipend','stipend_or_salary']:
            if key in d:
                m=d[key]
                if (m['min'] is not None or m['max'] is not None) and (not m['currency'] or m['unit']=='unknown'):fail('amount lacks currency/unit')
                if m['min'] is not None and m['max'] is not None and m['min']>m['max']:fail('amount range reversed')
        supported=set(); conflicting=set()
        for e in r['evidence']:
            s=src.get(e['source_id']);paths=set(e['paths'])
            if e['relation']=='contradicts':conflicting|=paths
            elif s and s['role']=='primary' and s['access_status']=='allowed' and s['reuse_status']=='metadata_allowed' and s['reviewed_at'] and s['reviewer'] and e['url']==s['url'] and (now-dt(e['observed_at'])).total_seconds()<=days*86400:supported|=paths
        if required-supported:fail('missing fresh primary evidence paths: '+', '.join(sorted(required-supported)))
        if required&conflicting:fail('unresolved critical contradiction')
    return errors
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--dataset',default='data',choices=['data','examples']);ap.add_argument('--as-of',help='RFC3339 timestamp for deterministic tests');args=ap.parse_args()
    for s in SC.values():Draft202012Validator.check_schema(s)
    errors=validate(ROOT/args.dataset,dt(args.as_of) if args.as_of else None)
    print('\n'.join(errors) if errors else f'PASS: {args.dataset} schema and starter policy checks (not live verification)');sys.exit(bool(errors))
