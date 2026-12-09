import gzip, json, sys, collections
D='/tmp/claude-0/s/350887551722/scratchpad/bc/botocore/data/s3/2006-03-01/'
m=json.load(gzip.open(D+'service-2.json.gz'))
S=m['shapes']; out='/home/user/s3firewall/research/catalog/'
def xml_schema(name, depth=0, seen=()):
    s=S[name]; t=s['type']
    if name in seen: return {'type':t,'recursive':name}
    r={'type':t}
    if 'enum' in s: r['enum']=s['enum']
    for k in ('min','max','pattern'):
        if k in s: r[k]=s[k]
    if t=='structure':
        r['required']=s.get('required',[])
        r['members']={}
        for mn,mv in s['members'].items():
            c=xml_schema(mv['shape'],depth+1,seen+(name,))
            if 'locationName' in mv: c['xmlName']=mv['locationName']
            if mv.get('xmlAttribute'): c['xmlAttribute']=True
            if mv.get('flattened') or S[mv['shape']].get('flattened'): c['flattened']=True
            r['members'][mn]=c
    elif t=='list':
        r['member']=xml_schema(s['member']['shape'],depth+1,seen+(name,))
        if 'locationName' in s['member']: r['member']['xmlName']=s['member']['locationName']
        if s.get('flattened'): r['flattened']=True
    elif t=='map':
        r['key']=S[s['key']['shape']]['type']; r['value']=S[s['value']['shape']]['type']
    return r
ops=[]; bodies={}
for name,o in sorted(m['operations'].items()):
    h=o['http']; uri=h['requestUri']
    path,_,q=uri.partition('?')
    qmark=[p for p in q.split('&') if p] if q else []
    e={'operation':name,'method':h['method'],'uri':uri,'path':path,
       'bucket_in_path':'{Bucket}' in path,'key_in_path':'{Key+}' in path,
       'query_markers':qmark,'headers':[], 'query_params':[], 'header_prefix_maps':[],
       'body':None,'checksum':o.get('httpChecksum'),'auth':o.get('authtype'),
       'unsigned_payload':o.get('unsignedPayload',False),
       'deprecated':o.get('deprecated',False),
       'static_ctx':o.get('staticContextParams')}
    if 'input' in o:
        ish=S[o['input']['shape']]; req=set(ish.get('required',[]))
        for mn,mv in ish['members'].items():
            loc=mv.get('location'); it={'name':mv.get('locationName'),'member':mn,'required':mn in req,'type':S[mv['shape']]['type']}
            if 'enum' in S[mv['shape']]: it['enum']=S[mv['shape']]['enum']
            if loc=='header': e['headers'].append(it)
            elif loc=='headers': e['header_prefix_maps'].append(it)
            elif loc=='querystring': e['query_params'].append(it)
        pl=ish.get('payload')
        if pl:
            pm=ish['members'][pl]; ps=S[pm['shape']]
            if ps['type']=='blob':
                e['body']={'kind':'blob','streaming':ps.get('streaming',False),'required':pl in req}
            else:
                root=pm.get('locationName',pm['shape'])
                e['body']={'kind':'xml','root':root,'shape':pm['shape'],'required':pl in req,
                           'xmlns':(pm.get('xmlNamespace') or {}).get('uri')}
                bodies[name]={'root':root,'schema':xml_schema(pm['shape'])}
        else:
            # non-payload body members (e.g. SelectObjectContent)
            bm={mn:mv for mn,mv in ish['members'].items() if 'location' not in mv}
            if bm:
                root=o['input'].get('locationName',o['input']['shape'])
                e['body']={'kind':'xml','root':root,'shape':o['input']['shape'],'required':True,
                           'xmlns':(o['input'].get('xmlNamespace') or {}).get('uri'),'implicit':True}
                sch={'type':'structure','required':[r for r in ish.get('required',[]) if r in bm],'members':{}}
                for mn,mv in bm.items():
                    c=xml_schema(mv['shape']); 
                    if 'locationName' in mv: c['xmlName']=mv['locationName']
                    sch['members'][mn]=c
                bodies[name]={'root':root,'schema':sch}
    out_sh=S[o['output']['shape']] if 'output' in o else None
    e['response_streaming']=bool(out_sh and out_sh.get('payload') and S[out_sh['members'][out_sh['payload']]['shape']].get('streaming'))
    ops.append(e)
json.dump({'source':'botocore '+__import__('sys').argv[1],'api_version':m['metadata']['apiVersion'],'operations':ops},open(out+'s3_operations.json','w'),indent=1)
json.dump(bodies,open(out+'s3_xml_bodies.json','w'),indent=1)
# dispatch ambiguity self-test: (method, level, sorted markers) must be unique, else needs header/param discriminator
def level(e): return 'object' if e['key_in_path'] else ('bucket' if e['bucket_in_path'] else 'service')
g=collections.defaultdict(list)
for e in ops: g[(e['method'],level(e),tuple(sorted(e['query_markers'])))].append(e['operation'])
amb={' '.join([k[0],k[1],'?'+'&'.join(k[2])]):v for k,v in g.items() if len(v)>1}
json.dump(amb,open(out+'dispatch_ambiguities.json','w'),indent=1)
# markdown table
with open(out+'s3_operations.md','w') as f:
    f.write('| Operation | Method | Level | Query markers | Body | Req. headers | # opt headers | Req. query |\n|---|---|---|---|---|---|---|---|\n')
    for e in ops:
        b=e['body']; bs='-' if not b else (b['kind']+(':'+b['root'] if b['kind']=='xml' else (' stream' if b['streaming'] else '')))
        f.write('| %s | %s | %s | %s | %s | %s | %d | %s |\n'%(e['operation'],e['method'],level(e),'&'.join(e['query_markers']) or '-',bs,
          ', '.join(h['name'] for h in e['headers'] if h['required']) or '-',sum(1 for h in e['headers'] if not h['required']),
          ', '.join(q['name'] for q in e['query_params'] if q['required']) or '-'))
# header -> ops
hm=collections.defaultdict(list)
for e in ops:
    for h in e['headers']: hm[h['name'].lower()].append(e['operation'])
    for h in e['header_prefix_maps']: hm[h['name'].lower()+'*'].append(e['operation'])
json.dump(dict(sorted(hm.items())),open(out+'header_to_operations.json','w'),indent=1)
qm=collections.defaultdict(list)
for e in ops:
    for q in e['query_params']: qm[q['name']].append(e['operation'])
    for q in e['query_markers']: qm[q+' (marker)'].append(e['operation'])
json.dump(dict(sorted(qm.items())),open(out+'query_to_operations.json','w'),indent=1)
print(len(ops),'ops;',len(bodies),'xml bodies;',len(hm),'headers;',len(qm),'query names;',len(amb),'ambiguous dispatch groups')
print('methods',collections.Counter(e['method'] for e in ops)); print('levels',collections.Counter(level(e) for e in ops))
print('blob bodies',[e['operation'] for e in ops if e['body'] and e['body']['kind']=='blob'])
print('no bucket in path',[e['operation'] for e in ops if not e['bucket_in_path']])
for k,v in amb.items(): print('AMB',k,v)
